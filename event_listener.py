#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
事件监听器模块

负责协调埋点测试的核心监听逻辑，包括：
- 事件文件加载和验证
- 实时日志监听和处理
- 事件统计和进度跟踪
- 用户交互和控制

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import pandas as pd
import threading
import time
import queue
import signal
import sys
from typing import List, Optional, Callable
from datetime import datetime
try:
    # 尝试相对导入
    from .config import get_config
    from .adb_manager import ADBManager
    from .log_parser import LogParser, EventStatistics, ParsedEvent
    from .screenshot_manager import ScreenshotManager
    from .report_generator import ReportGenerator
    from .error_monitor import ErrorMonitor, ErrorRecord
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config
    from adb_manager import ADBManager
    from log_parser import LogParser, EventStatistics, ParsedEvent
    from screenshot_manager import ScreenshotManager
    from report_generator import ReportGenerator
    from error_monitor import ErrorMonitor, ErrorRecord

class EventListener:
    """事件监听器 - 核心监听和协调类"""
    
    def __init__(self):
        # 读取全局配置（单例），所有模块共享同一份配置
        self.config = get_config()
        
        # 初始化各个管理器
        # ADB管理：设备连接、logcat、截图等基础能力
        self.adb_manager = ADBManager()
        # 日志解析：将原始logcat文本解析为埋点事件
        self.log_parser = LogParser()
        # 截图管理：负责触发截图、记录截图信息
        self.screenshot_manager = ScreenshotManager(self.adb_manager)
        # 报告生成：负责生成HTML报告与控制台摘要
        self.report_generator = ReportGenerator(self.screenshot_manager)
        # 错误监控：捕获APK运行期间的错误日志
        self.error_monitor = ErrorMonitor()
        
        # 监听状态
        self._is_listening = False
        self._stop_requested = False
        self._log_queue = queue.Queue()
        self._error_monitor_thread: Optional[threading.Thread] = None
        
        # 事件数据
        self.target_events: List[str] = []
        self.statistics = EventStatistics()
        self.test_start_time: Optional[datetime] = None
        
        # 回调函数
        self.on_event_found: Optional[Callable[[ParsedEvent, bool], None]] = None
        self.on_progress_update: Optional[Callable[[int, int, float], None]] = None
        
        # 设置信号处理
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self):
        """设置信号处理器以优雅地停止监听"""
        def signal_handler(signum, frame):
            print("\n🛑 接收到停止信号，正在优雅地停止监听...")
            self.stop_listening()
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def load_events_from_file(self, file_path: str = None) -> bool:
        """
        从Excel文件加载目标事件列表
        
        Args:
            file_path (str): Excel文件路径，默认使用配置中的路径
            
        Returns:
            bool: 加载是否成功
        """
        if file_path:
            # 若外部传入文件路径，优先使用并写入配置
            self.config.update_events_file_path(file_path)
        
        events_file = self.config.event.events_file_path
        if not events_file:
            print("❌ 未设置事件文件路径")
            return False
        
        try:
            print(f"📖 正在加载事件文件: {events_file}")
            df = pd.read_excel(events_file)
            
            if self.config.event.event_column_name not in df.columns:
                print(f"❌ 文件中未找到列 '{self.config.event.event_column_name}'")
                return False
            
            # 提取事件名称并过滤空值
            events = df[self.config.event.event_column_name].dropna().tolist()
            
            # 验证事件格式（命名规范、长度、非法字符等）
            valid_events = []
            for event in events:
                if self.log_parser.validate_event_format(str(event)):
                    valid_events.append(str(event))
                else:
                    print(f"⚠️ 跳过无效事件名称: {event}")
            
            self.target_events = valid_events
            
            if not self.target_events:
                print("❌ 未找到有效的事件名称")
                return False
            
            print(f"✅ 成功加载 {len(self.target_events)} 个事件")
            return True
            
        except Exception as e:
            print(f"❌ 加载事件文件失败: {e}")
            return False
    
    def prepare_for_listening(self) -> bool:
        """准备监听环境"""
        print("🔧 准备监听环境...")
        
        # 检查设备连接
        if not self.adb_manager.check_device_connection():
            print("❌ 未检测到Android设备连接")
            return False
        
        print("✅ Android设备已连接")
        
        # 设置日志级别
        if not self.adb_manager.setup_log_levels():
            print("⚠️ 部分日志级别设置失败，可能影响监听效果")
        
        # 清除logcat缓冲区
        if not self.adb_manager.clear_logcat_buffer():
            print("⚠️ logcat缓冲区清除失败")
        
        # 验证配置
        # 包括事件文件存在性、截图目录可写等
        if not self.config.validate():
            return False
        
        print("✅ 监听环境准备完成")
        return True
    
    def start_listening(self) -> bool:
        """开始监听埋点事件"""
        if self._is_listening:
            print("⚠️ 监听已在进行中")
            return False
        
        if not self.target_events:
            print("❌ 未加载目标事件列表")
            return False
        
        if not self.prepare_for_listening():
            return False
        
        print(f"\n🔍 开始监听埋点事件... (预期{len(self.target_events)}个事件)")
        print("=" * 50)
        
        # 重置状态
        self._stop_requested = False
        self.statistics.reset()
        self.screenshot_manager.reset()
        self.test_start_time = datetime.now()
        
        # 生成测试时间戳（用于错误日志目录）
        self._test_timestamp = self.test_start_time.strftime("%Y%m%d_%H%M%S")
        
        # 启动logcat监听（子进程 + 读取线程）
        if not self.adb_manager.start_logcat_monitoring(self._log_queue):
            return False
        
        self._is_listening = True
        
        # 启动日志处理线程：消费队列中的log并解析
        self._log_processing_thread = threading.Thread(target=self._process_logs, daemon=True)
        self._log_processing_thread.start()
        
        # 启动用户交互线程：预留交互能力（暂停/停止等）
        self._user_input_thread = threading.Thread(target=self._handle_user_input, daemon=True)
        self._user_input_thread.start()
        
        # 启动错误日志监控
        self._start_error_monitoring()
        
        print("ℹ️  提示: 按Ctrl+C停止监听，或等待所有埋点被发现")
        
        return True
    
    def _process_logs(self):
        """处理日志的主循环"""
        try:
            while self._is_listening and not self._stop_requested:
                try:
                    # 从队列获取日志（生产者为logcat读取线程）
                    msg_type, content = self._log_queue.get(timeout=1.0)
                    
                    if msg_type == 'log' and content:
                        self._handle_log_line(content)
                    elif msg_type == 'error':
                        print(f"⚠️ 日志读取错误: {content}")
                    elif msg_type == 'end':
                        print("📄 日志流结束")
                        break
                        
                except queue.Empty:
                    continue
                except Exception as e:
                    print(f"❌ 处理日志时出错: {e}")
                    break
                
                # 检查是否应该自动停止：当所有目标埋点均已覆盖
                if self._should_auto_stop():
                    print("\n🎉 所有埋点已找到，自动停止监听")
                    self._stop_requested = True
                    break
                    
        except Exception as e:
            print(f"❌ 日志处理线程异常: {e}")
        finally:
            self._is_listening = False
    
    def _handle_log_line(self, log_line: str):
        """处理单行日志"""
        # 解析日志行，返回匹配到的事件与该行日志类型
        events, log_type = self.log_parser.parse_log_line(log_line, self.target_events)
        
        for event in events:
            # 判断是否是首次发现
            is_first_time = event.event_name not in self.statistics.get_found_events()
            
            # 更新统计信息
            self.statistics.add_event(event)
            
            # 截图
            if self.config.screenshot.enabled:
                # 针对该事件按触发次数命名保存截图
                screenshot_record = self.screenshot_manager.take_screenshot_for_event(event.event_name)
                if screenshot_record and screenshot_record.success:
                    # 将截图信息添加到事件详情中
                    if event.event_name in self.statistics.event_details:
                        if 'screenshots' not in self.statistics.event_details[event.event_name]:
                            self.statistics.event_details[event.event_name]['screenshots'] = []
                        
                        self.statistics.event_details[event.event_name]['screenshots'].append({
                            'path': screenshot_record.file_path,
                            'timestamp': screenshot_record.timestamp,
                            'trigger_count': screenshot_record.trigger_count
                        })
            
            # 输出事件信息
            trigger_count = self.statistics.get_event_count(event.event_name)
            if is_first_time:
                print(f"✅ 首次发现埋点: '{event.event_name}' ({log_type.value})")
            else:
                print(f"🔄 埋点重复触发: '{event.event_name}' ({log_type.value}) [第{trigger_count}次]")
            
            # 输出参数信息
            if event.parameters:
                param_str = ' | '.join([f'{k}:{v}' for k, v in event.parameters.items()])
                print(f"   参数: {param_str}")
            
            # 调用回调函数
            if self.on_event_found:
                self.on_event_found(event, is_first_time)
            
            # 只在首次发现时显示进度，避免刷屏
            if is_first_time:
                self._show_progress()
            
            print("-" * 30)
    
    def _show_progress(self):
        """显示监听进度"""
        found_events = self.statistics.get_found_events()
        missing_events = set(self.target_events) - found_events
        coverage_rate = self.statistics.get_coverage_rate(len(self.target_events))
        
        print(f"📈 进度: {len(found_events)}/{len(self.target_events)} 已发现 ({coverage_rate:.1f}%)")
        
        # 只显示前10个未发现的，保持输出简洁
        if missing_events and len(missing_events) <= 10:
            sorted_missing = sorted(missing_events)
            missing_str = ", ".join(sorted_missing[:10])
            if len(missing_events) > 10:
                missing_str += f"... (还有{len(missing_events) - 10}个)"
            print(f"⏳ 待发现埋点 ({len(missing_events)}个): {missing_str}")
        
        # 调用进度回调
        if self.on_progress_update:
            self.on_progress_update(len(found_events), len(self.target_events), coverage_rate)
    
    def _should_auto_stop(self) -> bool:
        """检查是否应该自动停止"""
        if not self.config.event.auto_stop_when_complete:
            return False
        
        found_count = len(self.statistics.get_found_events())
        total_count = len(self.target_events)
        
        return found_count == total_count
    
    def _handle_user_input(self):
        """处理用户输入"""
        try:
            while self._is_listening and not self._stop_requested:
                time.sleep(0.5)
        except KeyboardInterrupt:
            self._stop_requested = True
            print("\n🛑 用户手动停止监听")
    
    def stop_listening(self):
        """停止监听"""
        if not self._is_listening:
            return
        
        print("\n🛑 正在停止监听...")
        self._stop_requested = True
        
        # 停止ADB监听
        # 终止子进程与读取线程，避免句柄泄漏
        self.adb_manager.stop_logcat_monitoring()
        
        # 停止错误日志监控
        self._stop_error_monitoring()
        
        # 等待线程结束
        if hasattr(self, '_log_processing_thread'):
            self._log_processing_thread.join(timeout=2)
        if hasattr(self, '_user_input_thread'):
            self._user_input_thread.join(timeout=1)
        if self._error_monitor_thread and self._error_monitor_thread.is_alive():
            self._error_monitor_thread.join(timeout=1)
        
        self._is_listening = False
        print("✅ 监听已停止")
    
    def generate_final_report(self) -> str:
        """生成最终测试报告"""
        if not self.test_start_time:
            print("⚠️ 未进行测试，无法生成报告")
            return ""
        
        print("\n" + "=" * 50)
        print("📊 埋点监听结果统计")
        print("=" * 50)
        
        # 显示控制台摘要：覆盖率/总触发/已发现列表
        # 生成文本格式的报告，包括覆盖率、总触发次数和已发现的事件列表
        summary = self.report_generator.generate_text_summary(self.target_events, self.statistics)
        print(summary)
        
        # 显示错误日志摘要
        if self.config.error_monitor.enabled:
            error_records = self.error_monitor.get_error_records()
            if error_records:
                print("\n⚠️ 监听期间捕获到错误日志:")
                preview_count = min(5, len(error_records))
                for idx in range(preview_count):
                    record = error_records[idx]
                    print(f"  {idx + 1}. [{record.timestamp}] {record.priority}/{record.tag} -> {record.message}")
                if len(error_records) > preview_count:
                    print(f"  ... 还有 {len(error_records) - preview_count} 条错误日志，可导出查看完整记录")
            else:
                print("\n✅ 监听期间未捕获到错误级别日志")
        
        # 生成HTML报告：包含详情、截图、参数表格
        # 根据统计数据和事件信息生成一个详细的HTML报告，包括事件详情、截图和参数表格
        print(f"\n🏁 监听已结束")
        found_events = self.statistics.get_found_events()
        if len(found_events) == len(self.target_events):
            print("🎉 所有埋点都已成功捕获！")

        print("\n📄 正在生成测试报告...")
        try:
            # 调用报告生成器生成HTML报告，传入目标事件、统计数据和测试开始时间
            report_filename = self.report_generator.generate_html_report(
                self.target_events, 
                self.statistics, 
                self.test_start_time,
                datetime.now()
            )
            return report_filename
        except Exception as e:
            print(f"❌ 生成报告时出错: {e}")
            return ""
    
    def get_device_info(self) -> dict:
        """获取设备信息"""
        return self.adb_manager.get_device_info()
    
    def get_listening_status(self) -> dict:
        """获取监听状态信息"""
        return {
            'is_listening': self._is_listening,
            'stop_requested': self._stop_requested,
            'target_events_count': len(self.target_events),
            'found_events_count': len(self.statistics.get_found_events()),
            'total_triggers': self.statistics.get_total_triggers(),
            'test_start_time': self.test_start_time.isoformat() if self.test_start_time else None,
            'coverage_rate': self.statistics.get_coverage_rate(len(self.target_events)) if self.target_events else 0,
            'error_logs_captured': len(self.error_monitor.get_error_records()) if self.config.error_monitor.enabled else 0
        }

    def _start_error_monitoring(self):
        """启动错误日志监控"""
        if not self.config.error_monitor.enabled:
            return

        # 清空历史记录
        self.error_monitor.clear_records()

        # 使用测试时间戳启动监控
        if not self.error_monitor.start(test_timestamp=self._test_timestamp):
            print("⚠️ 错误监控启动失败，将跳过错误日志捕获")
            return
        
        # 显示输出目录
        output_dir = self.error_monitor.get_output_dir()
        if output_dir:
            print(f"📁 错误日志将保存到: {output_dir}")

        def error_monitor_worker():
            error_queue = self.error_monitor.get_queue()
            while self._is_listening and not self._stop_requested:
                try:
                    record = error_queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                if record is None:
                    break

                if isinstance(record, ErrorRecord):
                    print(f"⚠️ 捕获错误日志: [{record.priority}/{record.tag}] {record.message}")

        self._error_monitor_thread = threading.Thread(target=error_monitor_worker, daemon=True)
        self._error_monitor_thread.start()

    def _stop_error_monitoring(self):
        """停止错误日志监控"""
        if self.config.error_monitor.enabled:
            # 停止监控
            self.error_monitor.stop()
            
            # 自动导出错误日志
            if self.error_monitor.get_error_records():
                self.error_monitor.auto_export_on_stop()
    
    def is_listening(self) -> bool:
        """检查是否正在监听"""
        return self._is_listening
