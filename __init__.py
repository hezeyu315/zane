#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
埋点测试框架包初始化文件

这个包提供了完整的Android应用埋点测试功能，包括：
- 配置管理
- ADB操作
- 日志解析
- 截图管理
- 报告生成
- 事件监听

主要类和模块:
- BuryingPointTestFramework: 主框架类
- EventListener: 事件监听器
- ADBManager: ADB操作管理器
- LogParser: 日志解析器
- ScreenshotManager: 截图管理器
- ReportGenerator: 报告生成器
- Config: 配置管理器

使用示例:
    from 埋点测试框架 import BuryingPointTestFramework
    
    framework = BuryingPointTestFramework()
    framework.run_test("events.xlsx")

作者: 埋点测试框架团队
版本: 1.0
创建时间: 2025-09-15
"""

__version__ = "1.0.0"
__author__ = "埋点测试框架团队"
__email__ = ""
__description__ = "结构化、框架化的Android应用埋点测试工具"

# 导入主要类和模块
try:
    from .config import Config, get_config
    from .adb_manager import ADBManager
    from .log_parser import LogParser, EventStatistics, ParsedEvent, LogType
    from .screenshot_manager import ScreenshotManager, ScreenshotRecord
    from .report_generator import ReportGenerator
    from .event_listener import EventListener
except ImportError:
    # 如果相对导入失败，尝试绝对导入
    from config import Config, get_config
    from adb_manager import ADBManager
    from log_parser import LogParser, EventStatistics, ParsedEvent, LogType
    from screenshot_manager import ScreenshotManager, ScreenshotRecord
    from report_generator import ReportGenerator
    from event_listener import EventListener

# 导入主框架类
try:
    from .埋点测试框架 import BuryingPointTestFramework
except ImportError:
    # 如果导入失败，提供一个备用的导入方式
    import sys
    import os
    from pathlib import Path
    
    # 添加当前目录到路径
    current_dir = Path(__file__).parent
    sys.path.insert(0, str(current_dir))
    
    try:
        from 埋点测试框架 import BuryingPointTestFramework
    except ImportError as e:
        print(f"警告: 无法导入主框架类: {e}")
        BuryingPointTestFramework = None

# 定义公开的API
__all__ = [
    # 主框架类
    'BuryingPointTestFramework',
    
    # 配置相关
    'Config',
    'get_config',
    
    # 核心管理器
    'ADBManager',
    'LogParser',
    'ScreenshotManager', 
    'ReportGenerator',
    'EventListener',
    
    # 数据结构
    'EventStatistics',
    'ParsedEvent',
    'ScreenshotRecord',
    'LogType',
    
    # 版本信息
    '__version__',
    '__author__',
    '__description__'
]

def get_framework_info():
    """获取框架信息"""
    return {
        'name': '埋点测试框架',
        'version': __version__,
        'author': __author__,
        'description': __description__,
        'modules': [
            'config - 配置管理',
            'adb_manager - ADB操作管理',
            'log_parser - 日志解析',
            'screenshot_manager - 截图管理',
            'report_generator - 报告生成',
            'event_listener - 事件监听'
        ]
    }

def create_framework():
    """创建框架实例的便捷函数"""
    if BuryingPointTestFramework is None:
        raise ImportError("无法导入主框架类，请检查安装")
    return BuryingPointTestFramework()

# 包级别的初始化
def _initialize_package():
    """包初始化函数"""
    try:
        # 检查必要的依赖
        import pandas
        import subprocess
        import threading
        import queue
        import re
        import json
        import time
        import sys
        import os
        from datetime import datetime
        from pathlib import Path
        
        return True
    except ImportError as e:
        print(f"警告: 缺少必要的依赖包: {e}")
        return False

# 执行包初始化
_package_initialized = _initialize_package()

if not _package_initialized:
    print("埋点测试框架初始化时发现依赖问题，部分功能可能不可用")
else:
    print(f"埋点测试框架 v{__version__} 初始化完成")
