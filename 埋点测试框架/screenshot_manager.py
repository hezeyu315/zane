#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
截图管理模块

负责管理埋点测试过程中的自动截图功能，包括：
- 截图文件命名和存储
- 截图触发策略
- 截图历史记录
- 截图文件管理

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import os
import re
from typing import Optional, List, Dict, Any
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path

try:
    # 尝试相对导入
    from .config import get_config
    from .adb_manager import ADBManager
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config
    from adb_manager import ADBManager


@dataclass
class ScreenshotRecord:
    """截图记录数据结构"""
    event_name: str
    trigger_count: int
    file_path: str
    timestamp: str
    file_size: int
    success: bool
    error_message: Optional[str] = None


class ScreenshotManager:
    """截图管理器"""
    
    def __init__(self, adb_manager: ADBManager):
        # 读取全局配置（单例），控制截图开关、目录、命名格式等
        self.config = get_config()
        # 注入 ADB 管理器，用于实际执行截图命令
        self.adb_manager = adb_manager
        # 记录所有截图结果（成功/失败）
        self.screenshot_records: List[ScreenshotRecord] = []
        # 记录每个事件已触发的截图次数（用于生成“第N次”）
        self.event_screenshot_counts: Dict[str, int] = {}
        
        # 创建截图目录
        self._ensure_screenshot_directory()
    
    def _ensure_screenshot_directory(self) -> None:
        """确保截图目录存在"""
        screenshot_dir = self.config.screenshot.get_screenshot_dir()
        try:
            os.makedirs(screenshot_dir, exist_ok=True)
            print(f"截图目录已准备: {screenshot_dir}")
        except Exception as e:
            print(f"创建截图目录失败: {e}")
            raise
    
    def take_screenshot_for_event(self, event_name: str) -> Optional[ScreenshotRecord]:
        """
        为特定事件拍摄截图
        
        Args:
            event_name (str): 事件名称
            
        Returns:
            Optional[ScreenshotRecord]: 截图记录，失败时返回None
        """
        # 若未开启截图功能则直接返回
        if not self.config.screenshot.enabled:
            return None
        
        # 更新事件截图计数（每次触发 +1）
        if event_name not in self.event_screenshot_counts:
            self.event_screenshot_counts[event_name] = 0
        self.event_screenshot_counts[event_name] += 1
        
        trigger_count = self.event_screenshot_counts[event_name]
        
        # 生成截图文件名（含日期、时间、事件名与第N次）
        filename = self._generate_screenshot_filename(event_name, trigger_count)
        file_path = os.path.join(self.config.screenshot.get_screenshot_dir(), filename)
        
        # 执行截图（ADB）
        success, error_message = self.adb_manager.take_screenshot(file_path)
        
        # 获取文件大小（仅成功截图时）
        file_size = 0
        if success and os.path.exists(file_path):
            try:
                file_size = os.path.getsize(file_path)
            except Exception:
                file_size = 0
        
        # 创建截图记录（含是否成功、错误信息、文件大小等）
        record = ScreenshotRecord(
            event_name=event_name,
            trigger_count=trigger_count,
            file_path=file_path,
            timestamp=datetime.now().strftime('%H:%M:%S'),
            file_size=file_size,
            success=success,
            error_message=error_message
        )
        
        self.screenshot_records.append(record)
        
        # 输出结果：成功显示大小，失败显示错误
        if success:
            print(f"截图已保存: {filename} ({self._format_file_size(file_size)})")
        else:
            print(f"截图失败: {error_message}")
        
        return record
    
    def _generate_screenshot_filename(self, event_name: str, trigger_count: int) -> str:
        """生成截图文件名"""
        # 清理事件名称中的特殊字符，避免非法文件名
        safe_event_name = self._sanitize_filename(event_name)
        
        # 生成时间戳（日期 + 时间）
        now = datetime.now()
        date_str = now.strftime(self.config.screenshot.date_format)
        time_str = now.strftime(self.config.screenshot.time_format)
        
        # 使用配置的文件名格式
        filename = self.config.screenshot.filename_format.format(
            date=date_str,
            timestamp=time_str,
            event_name=safe_event_name,
            count=trigger_count
        )
        
        return filename
    
    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名中的特殊字符"""
        # 替换不允许的字符为下划线，保持跨平台兼容
        sanitized = re.sub(r'[^\w\-_.]', '_', filename)
        # 移除连续的下划线
        sanitized = re.sub(r'_+', '_', sanitized)
        # 移除开头和结尾的下划线
        sanitized = sanitized.strip('_')
        # 限制长度
        if len(sanitized) > 50:
            sanitized = sanitized[:50]
        return sanitized
    
    def _format_file_size(self, size_bytes: int) -> str:
        """格式化文件大小显示"""
        # 以 B/KB/MB 友好显示文件大小
        if size_bytes < 1024:
            return f"{size_bytes}B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f}KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f}MB"
    
    def get_screenshots_for_event(self, event_name: str) -> List[ScreenshotRecord]:
        """获取特定事件的所有截图记录"""
        # 仅筛选指定事件对应的记录
        return [record for record in self.screenshot_records if record.event_name == event_name]
    
    def get_successful_screenshots(self) -> List[ScreenshotRecord]:
        """获取所有成功的截图记录"""
        # 过滤出 success=True 的记录
        return [record for record in self.screenshot_records if record.success]
    
    def get_failed_screenshots(self) -> List[ScreenshotRecord]:
        """获取所有失败的截图记录"""
        # 过滤出 success=False 的记录
        return [record for record in self.screenshot_records if not record.success]
    
    def get_total_screenshot_count(self) -> int:
        """获取总截图数量"""
        # 统计记录条目数
        return len(self.screenshot_records)
    
    def get_success_rate(self) -> float:
        """获取截图成功率"""
        if not self.screenshot_records:
            return 0.0
        
        successful_count = len(self.get_successful_screenshots())
        return (successful_count / len(self.screenshot_records)) * 100
    
    def cleanup_old_screenshots(self, days_to_keep: int = 7) -> int:
        """
        清理旧截图文件
        
        Args:
            days_to_keep (int): 保留天数
            
        Returns:
            int: 删除的文件数量
        """
        # 若目录不存在则无需清理
        if not os.path.exists(self.config.screenshot.get_screenshot_dir()):
            return 0
        
        deleted_count = 0
        cutoff_time = datetime.now().timestamp() - (days_to_keep * 24 * 3600)
        
        try:
            for filename in os.listdir(self.config.screenshot.get_screenshot_dir()):
                file_path = os.path.join(self.config.screenshot.get_screenshot_dir(), filename)
                
                if os.path.isfile(file_path):
                    file_time = os.path.getmtime(file_path)
                    if file_time < cutoff_time:
                        try:
                            os.remove(file_path)
                            deleted_count += 1
                        except Exception as e:
                            print(f"删除文件失败 {filename}: {e}")
        
        except Exception as e:
            print(f"清理截图目录时出错: {e}")
        
        if deleted_count > 0:
            print(f"已清理 {deleted_count} 个旧截图文件")
        
        return deleted_count
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取截图统计信息"""
        # 汇总当前会话的截图概况
        total_count = len(self.screenshot_records)
        successful_count = len(self.get_successful_screenshots())
        failed_count = len(self.get_failed_screenshots())
        
        # 计算总文件大小
        total_size = sum(record.file_size for record in self.get_successful_screenshots())
        
        # 按事件统计
        event_stats = {}
        for event_name, count in self.event_screenshot_counts.items():
            event_screenshots = self.get_screenshots_for_event(event_name)
            successful_screenshots = [r for r in event_screenshots if r.success]
            
            event_stats[event_name] = {
                'total_count': count,
                'successful_count': len(successful_screenshots),
                'failed_count': count - len(successful_screenshots),
                'total_size': sum(r.file_size for r in successful_screenshots)
            }
        
        return {
            'total_screenshots': total_count,
            'successful_screenshots': successful_count,
            'failed_screenshots': failed_count,
            'success_rate': self.get_success_rate(),
            'total_file_size': total_size,
            'total_file_size_formatted': self._format_file_size(total_size),
            'screenshot_directory': self.config.screenshot.get_screenshot_dir(),
            'event_statistics': event_stats
        }
    
    def export_screenshot_list(self, output_file: str = None) -> str:
        """
        导出截图列表到文件
        
        Args:
            output_file (str): 输出文件路径，默认为None（自动生成）
            
        Returns:
            str: 输出文件路径
        """
        if output_file is None:
            # 未显式指定输出文件时，使用时间戳自动生成
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            output_file = f"screenshot_list_{timestamp}.txt"
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write("埋点测试截图列表\n")
                f.write("=" * 50 + "\n")
                f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"总截图数: {len(self.screenshot_records)}\n")
                f.write(f"成功截图: {len(self.get_successful_screenshots())}\n")
                f.write(f"失败截图: {len(self.get_failed_screenshots())}\n\n")
                
                # 按事件分组显示
                for event_name in sorted(self.event_screenshot_counts.keys()):
                    f.write(f"事件: {event_name}\n")
                    f.write("-" * 30 + "\n")
                    
                    event_screenshots = self.get_screenshots_for_event(event_name)
                    for record in event_screenshots:
                        status = "✅" if record.success else "❌"
                        size_str = self._format_file_size(record.file_size) if record.success else "N/A"
                        f.write(f"{status} {record.timestamp} - 第{record.trigger_count}次 - {size_str}\n")
                        f.write(f"   文件: {record.file_path}\n")
                        if not record.success and record.error_message:
                            f.write(f"   错误: {record.error_message}\n")
                        f.write("\n")
                    
                    f.write("\n")
            
            print(f"截图列表已导出: {output_file}")
            return output_file
            
        except Exception as e:
            print(f"导出截图列表失败: {e}")
            return ""
    
    def reset(self) -> None:
        """重置截图管理器状态"""
        # 在每轮测试前清空历史截图记录与计数器
        self.screenshot_records.clear()
        self.event_screenshot_counts.clear()
        print("截图管理器状态已重置")
