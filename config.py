#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理模块

负责管理埋点测试框架的所有配置项，包括：
- ADB相关配置
- 日志级别配置
- 文件路径配置
- 截图配置
- 报告配置

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import os
from dataclasses import dataclass
from typing import List, Dict, Any
from pathlib import Path


@dataclass
class ADBConfig:
    """ADB相关配置"""
    logcat_tags: List[str] = None
    logcat_format: str = "time"
    clear_buffer_on_start: bool = True
    
    def __post_init__(self):
        if self.logcat_tags is None:
            self.logcat_tags = ["FA", "FA-SVC", "Unity"]


@dataclass
class ScreenshotConfig:
    """截图相关配置"""
    enabled: bool = True
    directory: str = "screenshots"
    filename_format: str = "{date}_{timestamp}_{event_name}_第{count}次.png"
    date_format: str = "%m%d"
    time_format: str = "%H%M%S"
    
    def get_screenshot_dir(self) -> str:
        """获取截图目录的完整路径"""
        return os.path.abspath(self.directory)


@dataclass
class ReportConfig:
    """报告相关配置"""
    filename_format: str = "埋点测试报告_{timestamp}.html"
    timestamp_format: str = "%Y%m%d_%H%M%S"
    auto_open_browser: bool = True
    template_style: str = "modern"  # modern, classic, minimal


@dataclass
class LogConfig:
    """日志解析相关配置"""
    verbose_tags: Dict[str, str] = None
    firebase_pattern: str = r'\[EventLog\]:Firebase:([^:]+):'
    exclude_patterns: List[str] = None
    
    def __post_init__(self):
        if self.verbose_tags is None:
            self.verbose_tags = {
                "FA": "log.tag.FA",
                "FA-SVC": "log.tag.FA-SVC", 
                "Unity": "log.tag.Unity"
            }
        if self.exclude_patterns is None:
            self.exclude_patterns = ["[EventLog]:Facebook:", "上报事件:"]


@dataclass
class ErrorMonitorConfig:
    """错误日志监控相关配置"""
    enabled: bool = True
    priority: str = "E"  # logcat优先级过滤，例如: V/D/I/W/E/F
    tags: List[str] = None  # 指定监听的日志Tag，为空时监听所有
    keywords: List[str] = None  # 额外关键字过滤，匹配到才视为错误
    include_fatal: bool = True  # 是否额外捕获FATAL级别
    buffer_size: int = 100  # 本地缓存的错误记录上限
    output_dir: str = "D:/test_results"  # 错误日志输出目录
    auto_create_timestamped_folder: bool = True  # 是否自动创建带时间戳的文件夹

    def __post_init__(self):
        if self.tags is None:
            self.tags = []
        if self.keywords is None:
            self.keywords = []
    
    def get_output_dir(self, timestamp: str = None) -> str:
        """获取错误日志输出目录"""
        if self.auto_create_timestamped_folder and timestamp:
            return os.path.join(self.output_dir, f"test_{timestamp}")
        return self.output_dir


@dataclass
class EventConfig:
    """事件相关配置"""
    events_file_path: str = ""
    event_column_name: str = "event_name"
    auto_stop_when_complete: bool = True
    max_monitoring_time: int = 3600  # 最大监听时间（秒）


class Config:
    """主配置类 - 单例模式"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        # 初始化各个配置模块
        self.adb = ADBConfig()
        self.screenshot = ScreenshotConfig()
        self.report = ReportConfig()
        self.log = LogConfig()
        self.error_monitor = ErrorMonitorConfig()
        self.event = EventConfig()
        
        # 项目根目录
        self.project_root = Path(__file__).parent
        
        self._initialized = True
    
    def load_from_file(self, config_file: str = None) -> None:
        """从配置文件加载配置（可选功能）"""
        if config_file and os.path.exists(config_file):
            # 这里可以实现从JSON/YAML文件加载配置的逻辑
            pass
    
    def update_events_file_path(self, file_path: str) -> None:
        """更新事件文件路径"""
        self.event.events_file_path = file_path
    
    def get_adb_logcat_command(self) -> str:
        """获取ADB logcat命令"""
        tags = " ".join(self.adb.logcat_tags)
        return f"adb logcat -v {self.adb.logcat_format} -s {tags}"
    
    def get_adb_verbose_commands(self) -> List[str]:
        """获取设置ADB日志级别的命令列表"""
        commands = []
        for tag, prop in self.log.verbose_tags.items():
            commands.append(f"adb shell setprop {prop} VERBOSE")
        return commands
    
    def validate(self) -> bool:
        """验证配置的有效性"""
        errors = []
        
        # 检查事件文件路径
        if not self.event.events_file_path:
            errors.append("事件文件路径未设置")
        elif not os.path.exists(self.event.events_file_path):
            errors.append(f"事件文件不存在: {self.event.events_file_path}")
        
        # 检查截图目录
        if self.screenshot.enabled:
            try:
                os.makedirs(self.screenshot.get_screenshot_dir(), exist_ok=True)
            except Exception as e:
                errors.append(f"无法创建截图目录: {e}")
        
        if errors:
            print("配置验证失败:")
            for error in errors:
                print(f"  ❌ {error}")
            return False
        
        return True
    
    def __str__(self) -> str:
        """配置信息的字符串表示"""
        return f"""
埋点测试框架配置:
├── ADB配置
│   ├── 监听标签: {', '.join(self.adb.logcat_tags)}
│   ├── 日志格式: {self.adb.logcat_format}
│   └── 启动时清除缓冲区: {self.adb.clear_buffer_on_start}
├── 截图配置
│   ├── 启用截图: {self.screenshot.enabled}
│   ├── 保存目录: {self.screenshot.directory}
│   └── 文件名格式: {self.screenshot.filename_format}
├── 报告配置
│   ├── 文件名格式: {self.report.filename_format}
│   └── 自动打开浏览器: {self.report.auto_open_browser}
├── 事件配置
│   ├── 事件文件: {self.event.events_file_path}
│   ├── 事件列名: {self.event.event_column_name}
│   └── 完成后自动停止: {self.event.auto_stop_when_complete}
├── 错误监控配置
│   ├── 启用错误监控: {self.error_monitor.enabled}
│   ├── 监听优先级: {self.error_monitor.priority}
│   ├── 监听标签: {', '.join(self.error_monitor.tags) if self.error_monitor.tags else '全部'}
│   ├── 关键字过滤: {', '.join(self.error_monitor.keywords) if self.error_monitor.keywords else '无'}
│   └── 输出目录: {self.error_monitor.output_dir}
└── 项目根目录: {self.project_root}
        """.strip()


# 全局配置实例
config = Config()


def get_config() -> Config:
    """获取全局配置实例"""
    return config
