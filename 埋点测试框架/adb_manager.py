#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ADB管理模块

负责所有与Android Debug Bridge (ADB) 相关的操作，包括：
- 执行ADB命令
- 设置日志级别
- 启动logcat监听
- 设备连接检查
- 截图操作

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import subprocess
import os
import time
from typing import Optional, List, Tuple
from datetime import datetime
import threading
import queue

try:
    # 尝试相对导入
    from .config import get_config
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config


class ADBManager:
    """ADB操作管理器"""
    
    def __init__(self):
        # 读取全局配置（单例），后续命令生成、开关控制依赖此配置
        self.config = get_config()
        self._logcat_process = None
        self._is_monitoring = False
        
    def check_device_connection(self) -> bool:
        """检查设备连接状态"""
        try:
            # 通过 adb devices 检查是否有设备处于 device 状态
            result = self.execute_command("adb devices")
            if result and "device" in result and "List of devices" in result:
                lines = result.strip().split('\n')
                # 检查是否有设备连接（除了标题行）
                device_lines = [line for line in lines[1:] if line.strip() and 'device' in line]
                return len(device_lines) > 0
            return False
        except Exception as e:
            print(f"❌ 检查设备连接失败: {e}")
            return False
    
    def execute_command(self, command: str, timeout: int = 30) -> Optional[str]:
        """
        执行ADB命令的通用函数
        
        Args:
            command (str): 要执行的ADB命令字符串
            timeout (int): 命令超时时间（秒）
        
        Returns:
            str: 命令执行结果的标准输出，如果失败返回None
        """
        try:
            # 使用 subprocess.run 同步执行命令，并捕获标准输出/错误
            result = subprocess.run(
                command, 
                shell=True, 
                check=True, 
                text=True, 
                capture_output=True,
                timeout=timeout
            )
            return result.stdout
        except subprocess.TimeoutExpired:
            print(f"⏰ ADB命令执行超时: {command}")
            return None
        except subprocess.CalledProcessError as e:
            print(f"❌ ADB命令执行失败: {command}")
            print(f"   错误信息: {e.stderr}")
            return None
        except Exception as e:
            print(f"❌ ADB命令执行异常: {e}")
            return None
    
    def setup_log_levels(self) -> bool:
        """设置日志级别为VERBOSE"""
        print("🔧 设置ADB日志级别...")
        
        commands = self.config.get_adb_verbose_commands()
        success_count = 0
        
        for command in commands:
            # 遍历配置中的日志Tag，逐个设置为 VERBOSE，提升日志可见度
            result = self.execute_command(command)
            if result is not None:
                success_count += 1
                tag = command.split('.')[-1].split()[0]
                print(f"   ✅ {tag} 日志级别已设置")
            else:
                tag = command.split('.')[-1].split()[0]
                print(f"   ❌ {tag} 日志级别设置失败")
        
        return success_count == len(commands)
    
    def clear_logcat_buffer(self) -> bool:
        """清除logcat缓冲区"""
        if not self.config.adb.clear_buffer_on_start:
            return True
            
        print("🧹 清除logcat缓冲区...")
        # 清空历史日志，避免旧日志干扰本次监听
        result = self.execute_command("adb logcat -c")
        if result is not None:
            print("   ✅ logcat缓冲区已清除")
            return True
        else:
            print("   ❌ logcat缓冲区清除失败")
            return False
    
    def start_logcat_monitoring(self, log_queue: queue.Queue) -> bool:
        """
        启动logcat监听
        
        Args:
            log_queue: 用于传递日志行的队列
            
        Returns:
            bool: 启动是否成功
        """
        if self._is_monitoring:
            print("⚠️ logcat监听已在运行中")
            return False
        
        # 依据配置生成 logcat 命令（格式与筛选Tag）
        logcat_command = self.config.get_adb_logcat_command()
        print(f"🎯 启动logcat监听: {logcat_command}")
        
        try:
            self._logcat_process = subprocess.Popen(
                logcat_command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='ignore'
            )
            
            self._is_monitoring = True
            
            # 启动日志读取线程：持续读取子进程输出并写入队列
            def read_logcat_output():
                try:
                    # 持续读取子进程的标准输出
                    while self._is_monitoring and self._logcat_process:
                        line = self._logcat_process.stdout.readline()
                        if not line:
                            # 如果读取到空行，表示子进程可能已结束
                            break
                        # 将读取到的日志行写入队列
                        log_queue.put(('log', line.strip()))
                except Exception as e:
                    # 如果读取过程中发生异常，写入错误信息到队列
                    log_queue.put(('error', f"读取logcat输出时出错: {e}"))
                finally:
                    # 监听结束后，写入结束标志到队列
                    log_queue.put(('end', None))
            
            # 创建并启动日志读取线程
            self._logcat_thread = threading.Thread(target=read_logcat_output, daemon=True)
            self._logcat_thread.start()
            
            print("   ✅ logcat监听已启动")
            return True
            
        except Exception as e:
            print(f"   ❌ 启动logcat监听失败: {e}")
            self._is_monitoring = False
            return False
    
    def stop_logcat_monitoring(self) -> None:
        """停止logcat监听"""
        if not self._is_monitoring:
            return
        
        print("🛑 停止logcat监听...")
        self._is_monitoring = False
        
        if self._logcat_process:
            try:
                # 优先尝试优雅终止；若超时则强制kill
                self._logcat_process.terminate()
                self._logcat_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                # 如果优雅终止超时，强制kill进程
                self._logcat_process.kill()
            except Exception as e:
                # 如果终止进程过程中发生异常，打印错误信息
                print(f"⚠️ 停止logcat进程时出错: {e}")
            finally:
                self._logcat_process = None
        
        print("   ✅ logcat监听已停止")
    
    def take_screenshot(self, filename: str) -> Tuple[bool, Optional[str]]:
        """
        执行截图操作
        
        Args:
            filename (str): 截图文件的完整路径
            
        Returns:
            Tuple[bool, Optional[str]]: (是否成功, 错误信息)
        """
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(filename), exist_ok=True)
            
            # 执行截图命令
            # 通过 adb exec-out 将PNG流输出到本地文件
            screenshot_cmd = f'adb exec-out screencap -p > "{filename}"'
            result = subprocess.run(
                screenshot_cmd, 
                shell=True, 
                capture_output=True, 
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                # 检查文件是否创建成功且有内容
                if os.path.exists(filename) and os.path.getsize(filename) > 0:
                    return True, None
                else:
                    return False, "截图文件创建失败或为空"
            else:
                return False, f"截图命令执行失败: {result.stderr}"
                
        except subprocess.TimeoutExpired:
            return False, "截图操作超时"
        except Exception as e:
            return False, f"截图操作异常: {str(e)}"
    
    def get_device_info(self) -> dict:
        """获取设备信息"""
        info = {
            'model': 'Unknown',
            'android_version': 'Unknown',
            'sdk_version': 'Unknown',
            'manufacturer': 'Unknown'
        }
        
        try:
            # 获取设备型号
            model = self.execute_command("adb shell getprop ro.product.model")
            if model:
                info['model'] = model.strip()
            
            # 获取Android版本
            version = self.execute_command("adb shell getprop ro.build.version.release")
            if version:
                info['android_version'] = version.strip()
            
            # 获取SDK版本
            sdk = self.execute_command("adb shell getprop ro.build.version.sdk")
            if sdk:
                info['sdk_version'] = sdk.strip()
            
            # 获取制造商
            manufacturer = self.execute_command("adb shell getprop ro.product.manufacturer")
            if manufacturer:
                info['manufacturer'] = manufacturer.strip()
                
        except Exception as e:
            print(f"⚠️ 获取设备信息时出错: {e}")
        
        return info
    
    def is_monitoring(self) -> bool:
        """检查是否正在监听"""
        return self._is_monitoring
    
    def __del__(self):
        """析构函数，确保资源清理"""
        self.stop_logcat_monitoring()
