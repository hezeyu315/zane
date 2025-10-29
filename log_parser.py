#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志解析模块

负责解析Android设备的logcat输出，识别和提取埋点事件，包括：
- Firebase EventLog格式解析
- FA/FA-SVC日志格式解析
- 参数提取和验证
- 日志过滤和去重

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import re
from typing import List, Tuple, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

try:
    # 尝试相对导入
    from .config import get_config
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config


class LogType(Enum):
    """日志类型枚举"""
    FIREBASE_EVENT = "Firebase EventLog"
    FA_LOG = "FA日志"
    FA_SVC_LOG = "FA-SVC日志"
    UNITY_LOG = "Unity日志"
    UNKNOWN = "Unknown"


@dataclass
class ParsedEvent:
    """解析后的事件数据结构"""
    event_name: str
    log_type: LogType
    timestamp: str
    parameters: Dict[str, Any]
    raw_log: str
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().strftime('%H:%M:%S')


class LogParser:
    """日志解析器"""
    
    def __init__(self):
        # 读取全局配置（单例），用于控制解析规则与过滤策略
        self.config = get_config()
        
        # 编译正则表达式以提高性能（初始化阶段只做一次）
        self._firebase_pattern = re.compile(self.config.log.firebase_pattern)
        self._param_pattern = re.compile(r'key=([^,|]+),value=([^,|]+)')
        
        # 时间戳提取模式（从logcat时间前缀中抓取精确时间）
        self._timestamp_pattern = re.compile(r'(\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3})')
    
    def parse_log_line(self, log_line: str, target_events: List[str]) -> Tuple[List[ParsedEvent], LogType]:
        """
        解析单行日志，提取埋点事件
        
        Args:
            log_line (str): 原始日志行
            target_events (List[str]): 目标事件名称列表
            
        Returns:
            Tuple[List[ParsedEvent], LogType]: (解析到的事件列表, 日志类型)
        """
        if not log_line or not log_line.strip():
            return [], LogType.UNKNOWN
        
        # 步骤1：根据排除规则（噪声/无关日志）提前过滤
        if self._should_exclude_log(log_line):
            return [], LogType.UNKNOWN
        
        # 步骤2：提取时间戳（若缺失则使用当前时间）
        timestamp = self._extract_timestamp(log_line)
        
        # 步骤3：优先匹配 Firebase EventLog（结构化更明确）
        firebase_events = self._parse_firebase_eventlog(log_line, target_events, timestamp)
        if firebase_events:
            return firebase_events, LogType.FIREBASE_EVENT
        
        # 步骤4：回退到其他日志格式（FA/FA-SVC/Unity/普通文本）
        other_events = self._parse_other_logs(log_line, target_events, timestamp)
        if other_events:
            log_type = self._determine_log_type(log_line)
            return other_events, log_type
        
        return [], LogType.UNKNOWN
    
    def _should_exclude_log(self, log_line: str) -> bool:
        """检查是否应该排除此日志行"""
        # 遍历配置中的排除关键词，命中则过滤
        for pattern in self.config.log.exclude_patterns:
            if pattern in log_line:
                return True
        return False
    
    def _extract_timestamp(self, log_line: str) -> str:
        """从日志行中提取时间戳"""
        # 优先使用日志中自带的时间戳，避免本地时间偏差
        match = self._timestamp_pattern.search(log_line)
        if match:
            return match.group(1)
        return datetime.now().strftime('%H:%M:%S.%f')[:-3]
    
    def _parse_firebase_eventlog(self, log_line: str, target_events: List[str], timestamp: str) -> List[ParsedEvent]:
        """解析Firebase EventLog格式"""
        # 快速判断：无特征前缀直接返回
        if "[EventLog]:Firebase:" not in log_line:
            return []
        
        match = self._firebase_pattern.search(log_line)
        if not match:
            return []
        
        # 解析事件名并校验是否在目标列表中
        event_name = match.group(1)
        if event_name not in target_events:
            return []
        
        # 提取参数（key=value对），并进行类型转换
        parameters = self._extract_firebase_parameters(log_line)
        
        event = ParsedEvent(
            event_name=event_name,
            log_type=LogType.FIREBASE_EVENT,
            timestamp=timestamp,
            parameters=parameters,
            raw_log=log_line
        )
        
        return [event]
    
    def _parse_other_logs(self, log_line: str, target_events: List[str], timestamp: str) -> List[ParsedEvent]:
        """解析其他格式的日志"""
        found_events = []
        
        # 采用简单包含匹配，命中则构造事件（可按需替换为更严格规则）
        for event_name in target_events:
            if event_name in log_line:
                # 简单的字符串匹配，可以根据需要扩展为更复杂的模式匹配
                event = ParsedEvent(
                    event_name=event_name,
                    log_type=LogType.FA_LOG,  # 默认类型，会在上层函数中重新确定
                    timestamp=timestamp,
                    parameters={},
                    raw_log=log_line
                )
                found_events.append(event)
                break  # 避免重复匹配
        
        return found_events
    
    def _extract_firebase_parameters(self, log_line: str) -> Dict[str, Any]:
        """从Firebase EventLog中提取参数"""
        parameters = {}
        
        # 使用正则表达式提取key=value对
        matches = self._param_pattern.findall(log_line)
        for key, value in matches:
            # 尝试转换数值类型
            converted_value = self._convert_parameter_value(value)
            parameters[key] = converted_value
        
        return parameters
    
    def _convert_parameter_value(self, value: str) -> Any:
        """转换参数值的类型"""
        # 去除引号
        value = value.strip('\"\'')
        
        # 尝试转换为数字
        try:
            if '.' in value:
                return float(value)
            else:
                return int(value)
        except ValueError:
            pass
        
        # 尝试转换为布尔值
        if value.lower() in ('true', 'false'):
            return value.lower() == 'true'
        
        # 返回字符串
        return value
    
    def _determine_log_type(self, log_line: str) -> LogType:
        """根据日志内容确定日志类型"""
        # 基于关键字的启发式判定：FA-SVC / Unity / FA / Unknown
        if "FA-SVC" in log_line:
            return LogType.FA_SVC_LOG
        elif "Unity" in log_line:
            return LogType.UNITY_LOG
        elif "FA" in log_line:
            return LogType.FA_LOG
        else:
            return LogType.UNKNOWN
    
    def batch_parse_logs(self, log_lines: List[str], target_events: List[str]) -> List[ParsedEvent]:
        """
        批量解析日志行
        
        Args:
            log_lines (List[str]): 日志行列表
            target_events (List[str]): 目标事件名称列表
            
        Returns:
            List[ParsedEvent]: 解析到的所有事件
        """
        # 聚合所有解析到的事件，保持输入顺序遍历
        all_events = []
        
        for log_line in log_lines:
            events, _ = self.parse_log_line(log_line, target_events)
            all_events.extend(events)
        
        return all_events
    
    def validate_event_format(self, event_name: str) -> bool:
        """验证事件名称格式是否有效"""
        # 基础校验：非空、类型正确
        if not event_name or not isinstance(event_name, str):
            return False
        
        # 长度限制：1~100；过长/过短均不符合规范
        if len(event_name) > 100 or len(event_name) < 1:
            return False
        
        # 黑名单字符：HTML与控制字符，避免影响展示与解析
        invalid_chars = ['<', '>', '"', "'", '&', '\n', '\r', '\t']
        for char in invalid_chars:
            if char in event_name:
                return False
        
        return True
    
    def get_supported_log_types(self) -> List[LogType]:
        """获取支持的日志类型列表"""
        return [
            LogType.FIREBASE_EVENT,
            LogType.FA_LOG,
            LogType.FA_SVC_LOG,
            LogType.UNITY_LOG
        ]


class EventStatistics:
    """事件统计信息"""
    
    def __init__(self):
        # 计数：事件名 -> 触发次数
        self.event_counts: Dict[str, int] = {}
        # 详情：事件名 -> {log类型、触发次数、参数历史、首次/最后时间等}
        self.event_details: Dict[str, Dict[str, Any]] = {}
        # 首次/最后发现时间
        self.first_seen: Dict[str, str] = {}
        self.last_seen: Dict[str, str] = {}
        # 参数历史：用于分析参数变化趋势
        self.parameters_history: Dict[str, List[Dict[str, Any]]] = {}
    
    def add_event(self, event: ParsedEvent) -> None:
        """添加事件到统计中"""
        event_name = event.event_name
        
        # 更新计数（若不存在则初始化为0再+1）
        self.event_counts[event_name] = self.event_counts.get(event_name, 0) + 1
        
        # 更新首次和最后发现时间
        if event_name not in self.first_seen:
            self.first_seen[event_name] = event.timestamp
        self.last_seen[event_name] = event.timestamp
        
        # 更新详细信息
        if event_name not in self.event_details:
            self.event_details[event_name] = {
                'log_type': event.log_type.value,
                'trigger_count': 0,
                'parameters': [],
                'screenshots': []
            }
        
        self.event_details[event_name]['trigger_count'] = self.event_counts[event_name]
        self.event_details[event_name]['first_seen'] = self.first_seen[event_name]
        self.event_details[event_name]['last_seen'] = self.last_seen[event_name]
        
        # 更新参数历史
        if event.parameters:
            if event_name not in self.parameters_history:
                self.parameters_history[event_name] = []
            
            # 避免重复的参数组合
            if event.parameters not in self.parameters_history[event_name]:
                self.parameters_history[event_name].append(event.parameters)
                self.event_details[event_name]['parameters'].append(event.parameters)
    
    def get_event_count(self, event_name: str) -> int:
        """获取事件触发次数"""
        return self.event_counts.get(event_name, 0)
    
    def get_found_events(self) -> set:
        """获取已发现的事件集合"""
        # 使用集合便于做差集运算，统计覆盖率
        return set(self.event_counts.keys())
    
    def get_coverage_rate(self, total_events: int) -> float:
        """计算覆盖率"""
        if total_events == 0:
            return 0.0
        return (len(self.event_counts) / total_events) * 100
    
    def get_total_triggers(self) -> int:
        """获取总触发次数"""
        return sum(self.event_counts.values())
    
    def reset(self) -> None:
        """重置统计信息"""
        # 在每轮测试开始前重置所有统计状态
        self.event_counts.clear()
        self.event_details.clear()
        self.first_seen.clear()
        self.last_seen.clear()
        self.parameters_history.clear()
