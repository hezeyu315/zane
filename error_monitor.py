#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
错误日志监控模块

负责在埋点测试过程中实时捕获APK运行时的错误日志，并提供：
- 独立的logcat监听线程
- 错误日志结构化记录
- 关键字过滤与自定义Tag过滤
- 错误记录的查询与导出

作者: 埋点测试框架
创建时间: 2025-10-29
"""

import subprocess
import threading
import queue
import re
import os
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Deque

try:
    # 尝试相对导入
    from .config import get_config
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config


# 日志行解析正则 (adb logcat -v time)
# 格式示例: 10-29 14:30:00.123  1234- 5678/com.example.app E/AndroidRuntime: message
LOG_LINE_PATTERN = re.compile(
    r"^(?P<date>\d{2}-\d{2})\s+"
    r"(?P<time>\d{2}:\d{2}:\d{2}\.\d{3})\s+"
    r"(?P<pid>\d+)-\s*(?P<tid>\d+)/(?P<process>[^\s]+)\s+"
    r"(?P<priority>[VDIWEF])/(?P<tag>[^:]+):\s+"
    r"(?P<message>.*)$"
)


@dataclass
class ErrorRecord:
    """结构化的错误日志记录"""
    timestamp: str
    priority: str
    tag: str
    message: str
    raw: str
    process: Optional[str] = None
    pid: Optional[int] = None
    tid: Optional[int] = None


class ErrorMonitor:
    """错误日志监控器"""

    def __init__(self):
        self.config = get_config()
        self._process: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._queue: "queue.Queue[str]" = queue.Queue()
        self._is_monitoring: bool = False
        self._stop_requested: bool = False
        self._records: Deque[ErrorRecord] = deque(
            maxlen=max(10, self.config.error_monitor.buffer_size)
        )
        self._test_timestamp: Optional[str] = None  # 测试时间戳
        self._output_dir: Optional[str] = None  # 实际输出目录

    # ------------------------------------------------------------------
    # 公共接口
    # ------------------------------------------------------------------
    def start(self, test_timestamp: str = None) -> bool:
        """
        启动错误日志监控
        
        Args:
            test_timestamp: 测试时间戳，用于创建带时间戳的输出目录
        """
        if self._is_monitoring:
            print("⚠️ 错误监控已在运行中")
            return False

        if not self.config.error_monitor.enabled:
            print("⚠️ 错误监控已被禁用，跳过启动")
            return False
        
        # 设置时间戳和输出目录
        if test_timestamp:
            self._test_timestamp = test_timestamp
        else:
            self._test_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self._output_dir = self.config.error_monitor.get_output_dir(self._test_timestamp)
        
        # 创建输出目录
        try:
            os.makedirs(self._output_dir, exist_ok=True)
        except Exception as e:
            print(f"⚠️ 创建错误日志目录失败: {e}")

        command = self._build_logcat_command()
        try:
            self._process = subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="ignore",
            )
        except Exception as exc:
            print(f"❌ 启动错误监控失败: {exc}")
            return False

        self._is_monitoring = True
        self._stop_requested = False

        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()

        print(f"🛡️ 错误监控已启动 (命令: {command})")
        return True

    def stop(self) -> None:
        """停止错误日志监控"""
        if not self._is_monitoring:
            return

        print("🛑 停止错误监控...")
        self._stop_requested = True
        self._is_monitoring = False

        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            except Exception as exc:
                print(f"⚠️ 停止错误监控进程时出错: {exc}")
            finally:
                self._process = None

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1)

        print("✅ 错误监控已停止")

    def is_running(self) -> bool:
        """检查监控是否运行中"""
        return self._is_monitoring

    def get_error_records(self) -> List[ErrorRecord]:
        """获取当前缓存的错误记录列表"""
        return list(self._records)

    def export_to_text(self, file_path: str = None) -> bool:
        """
        将错误记录导出到文本文件
        
        Args:
            file_path: 文件路径，如果为None则自动生成
        """
        if not file_path:
            # 自动生成文件名
            if not self._output_dir:
                self._output_dir = self.config.error_monitor.get_output_dir(
                    self._test_timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
                )
            os.makedirs(self._output_dir, exist_ok=True)
            file_path = os.path.join(self._output_dir, "error_logs.txt")
        
        try:
            with open(file_path, "w", encoding="utf-8") as fp:
                fp.write(f"错误日志报告\n")
                fp.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                fp.write(f"总计: {len(self._records)} 条错误日志\n")
                fp.write("=" * 80 + "\n\n")
                
                for idx, record in enumerate(self._records, 1):
                    fp.write(f"[{idx}] [{record.timestamp}] {record.priority}/{record.tag} ")
                    if record.pid and record.tid:
                        fp.write(f"(pid:{record.pid} tid:{record.tid})\n")
                    else:
                        fp.write("\n")
                    fp.write(f"消息: {record.message}\n")
                    if record.process:
                        fp.write(f"进程: {record.process}\n")
                    fp.write(f"原始日志: {record.raw}\n")
                    fp.write("-" * 80 + "\n\n")
            
            print(f"📝 错误日志已导出到: {file_path}")
            return True
        except Exception as exc:
            print(f"❌ 导出错误日志失败: {exc}")
            return False
    
    def auto_export_on_stop(self) -> bool:
        """停止时自动导出错误日志"""
        if not self._records:
            return True
        
        return self.export_to_text()
    
    def get_output_dir(self) -> Optional[str]:
        """获取当前输出目录"""
        return self._output_dir

    # ------------------------------------------------------------------
    # 内部实现
    # ------------------------------------------------------------------
    def _build_logcat_command(self) -> str:
        """构建用于捕获错误日志的logcat命令"""
        cfg = self.config.error_monitor
        priority = (cfg.priority or "E").upper()
        tags = cfg.tags or []

        filters: List[str] = []
        if tags:
            filters.extend(f"{tag}:{priority}" for tag in tags)
        else:
            filters.append(f"*:{priority}")

        if cfg.include_fatal and priority != "F":
            filters.append("*:F")

        filter_str = " ".join(filters)
        return f"adb logcat -v time {filter_str}"

    def _read_loop(self) -> None:
        """读取logcat输出并解析错误日志"""
        assert self._process is not None

        stdout = self._process.stdout
        if stdout is None:
            print("⚠️ 未能获取错误监控输出流")
            return

        keywords = [kw.lower() for kw in (self.config.error_monitor.keywords or [])]

        try:
            while not self._stop_requested:
                line = stdout.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue

                if keywords and not any(kw in line.lower() for kw in keywords):
                    continue

                record = self._parse_log_line(line)
                if record is None:
                    record = ErrorRecord(
                        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        priority="?",
                        tag="?",
                        message=line,
                        raw=line,
                    )
                self._records.append(record)
                self._queue.put(record)
        except Exception as exc:
            print(f"⚠️ 错误监控读取线程异常: {exc}")
        finally:
            self._is_monitoring = False
            self._queue.put(None)

    def _parse_log_line(self, line: str) -> Optional[ErrorRecord]:
        """解析单行logcat错误日志"""
        match = LOG_LINE_PATTERN.match(line)
        if not match:
            return None

        timestamp = self._combine_timestamp(
            match.group("date"), match.group("time")
        )
        try:
            pid_val = int(match.group("pid"))
        except (TypeError, ValueError):
            pid_val = None
        try:
            tid_val = int(match.group("tid"))
        except (TypeError, ValueError):
            tid_val = None

        return ErrorRecord(
            timestamp=timestamp,
            priority=match.group("priority"),
            tag=match.group("tag"),
            message=match.group("message"),
            raw=line,
            process=match.group("process"),
            pid=pid_val,
            tid=tid_val,
        )

    @staticmethod
    def _combine_timestamp(log_date: str, log_time: str) -> str:
        """将logcat中的日期与时间组合成完整时间戳"""
        current_year = datetime.now().year
        try:
            dt = datetime.strptime(f"{current_year}-{log_date} {log_time}", "%Y-%m-%d %H:%M:%S.%f")
            return dt.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        except ValueError:
            return f"{log_date} {log_time}"

    # ------------------------------------------------------------------
    # 队列接口（预留给外部监听）
    # ------------------------------------------------------------------
    def get_queue(self) -> "queue.Queue[Optional[ErrorRecord]]":
        """获取错误记录队列，用于实时消费错误日志"""
        return self._queue

    def clear_records(self) -> None:
        """清空错误记录缓存"""
        self._records.clear()

    def __del__(self):
        self.stop()
