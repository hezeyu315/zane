#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
埋点测试框架 - 主应用入口 (英文文件名版本)

这是一个结构化、框架化的埋点测试工具，提供了完整的埋点监听、
统计、截图和报告生成功能。

主要特性:
- 模块化设计，易于维护和扩展
- 支持多种日志格式 (Firebase EventLog, FA/FA-SVC, Unity)
- 自动截图功能
- 美观的HTML报告生成
- 实时进度监控
- 优雅的错误处理

使用方法:
1. 准备events.xlsx文件，包含需要测试的埋点列表
2. 确保Android设备已连接并开启ADB调试
3. 运行此脚本: python main.py [events_file_path]
4. 按Ctrl+C停止监听或等待所有埋点被发现
5. 查看生成的HTML报告和截图

作者: 埋点测试框架
创建时间: 2025-09-15
版本: 1.0
"""

import sys
import os
import glob
from pathlib import Path

# 添加当前目录到Python路径，以便导入模块
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

try:
    # 尝试相对导入
    from .config import get_config
    from .event_listener import EventListener
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config
    from event_listener import EventListener


class BuryingPointTestFramework:
    """埋点测试框架主类"""
    
    def __init__(self):
        # 初始化配置与核心组件
        # 获取全局配置实例（单例），后续模块统一从此处读取配置
        self.config = get_config()
        # 创建事件监听器，负责ADB、日志解析、截图、报告等协调
        self.event_listener = EventListener()
        
        # 设置回调函数
        self.event_listener.on_event_found = self._on_event_found
        self.event_listener.on_progress_update = self._on_progress_update
    
    def _on_event_found(self, event, is_first_time):
        """事件发现回调"""
        # 这里可以添加自定义的事件处理逻辑
        pass
    
    def _on_progress_update(self, found_count, total_count, coverage_rate):
        """进度更新回调"""
        # 这里可以添加自定义的进度处理逻辑
        pass
    
    def setup_configuration(self, events_file_path: str = None):
        """设置配置"""
        print("🔧 配置埋点测试框架...")
        
        # 如果提供了事件文件路径，更新配置
        if events_file_path:
            # 将命令行或外部传入的事件文件路径写入配置
            self.config.update_events_file_path(events_file_path)
        
        # 显示当前配置
        # 便于在控制台快速确认各模块配置是否符合预期
        print(self.config)
        
        return True
    
    def run_test(self, events_file_path: str = None):
        """运行埋点测试"""
        try:
            print("🚀 启动埋点测试框架")
            print("=" * 60)
            
            # 步骤1：设置配置
            # 包含事件文件路径、截图与报告设置、ADB日志标签等
            if not self.setup_configuration(events_file_path):
                return False
            
            # 步骤2：询问是否清理历史测试结果（HTML报告与截图）
            if not self.ask_user_cleanup():
                return False
            
            # 步骤3：加载事件文件（events.xlsx），获取目标埋点列表
            if not self.event_listener.load_events_from_file():
                return False
            
            # 步骤4：显示设备信息（便于排查设备连接与环境问题）
            device_info = self.event_listener.get_device_info()
            print(f"\n📱 设备信息:")
            print(f"   型号: {device_info['model']}")
            print(f"   制造商: {device_info['manufacturer']}")
            print(f"   Android版本: {device_info['android_version']}")
            print(f"   SDK版本: {device_info['sdk_version']}")
            
            # 步骤5：启动日志监听（logcat），进入埋点捕获阶段
            if not self.event_listener.start_listening():
                return False
            
            # 步骤6：阻塞等待监听完成（期间可加入超时/进度等检查）
            self._wait_for_completion()
            
            # 步骤7：生成最终HTML报告，汇总统计与截图
            report_file = self.event_listener.generate_final_report()
            
            if report_file:
                print(f"\n🎯 测试完成！报告文件: {report_file}")
            
            return True
            
        except KeyboardInterrupt:
            print("\n🛑 用户中断测试")
            self.event_listener.stop_listening()
            
            # 即使被中断也生成报告
            report_file = self.event_listener.generate_final_report()
            if report_file:
                print(f"\n📄 已生成部分测试报告: {report_file}")
            
            return False
            
        except Exception as e:
            print(f"\n❌ 测试过程中发生异常: {e}")
            self.event_listener.stop_listening()
            return False
    
    def _wait_for_completion(self):
        """等待监听完成"""
        import time
        
        try:
            # 轮询监听状态，直至外部条件满足（如覆盖率达标、全部触发、手动中断等）
            while self.event_listener.is_listening():
                time.sleep(1)
                
                # 可以在这里添加定期状态检查
                # status = self.event_listener.get_listening_status()
                # 例如：超时检查、进度通知等
                
        except KeyboardInterrupt:
            # 重新抛出KeyboardInterrupt以便上层处理
            raise
    
    def clean_previous_results(self):
        """清理之前的测试结果文件"""
        try:
            cleaned_files = []
            cleaned_dirs = []
            
            # 1) 清理HTML报告文件（埋点测试报告_*.html）
            html_pattern = "埋点测试报告_*.html"
            html_files = glob.glob(html_pattern)
            for file in html_files:
                if os.path.exists(file):
                    os.remove(file)
                    cleaned_files.append(file)
            
            # 2) 清理截图目录中的历史截图（.png）
            screenshot_dir = self.config.screenshot.get_screenshot_dir()
            if os.path.exists(screenshot_dir):
                screenshot_files = glob.glob(os.path.join(screenshot_dir, "*.png"))
                for file in screenshot_files:
                    if os.path.exists(file):
                        os.remove(file)
                        cleaned_files.append(file)
            
            # 3) 清理错误日志目录（D:/test_results/test_*）
            error_log_base_dir = self.config.error_monitor.output_dir
            if os.path.exists(error_log_base_dir):
                import shutil
                # 查找所有test_开头的目录
                for item in os.listdir(error_log_base_dir):
                    item_path = os.path.join(error_log_base_dir, item)
                    if os.path.isdir(item_path) and item.startswith("test_"):
                        try:
                            shutil.rmtree(item_path)
                            cleaned_dirs.append(item_path)
                        except Exception as e:
                            print(f"   ⚠️ 清理目录失败 {item_path}: {e}")
            
            # 4) 清理其他可能的临时文件（日志/临时/测试数据等）
            temp_patterns = ["*.log", "*.tmp", "test_*.xlsx"]
            for pattern in temp_patterns:
                temp_files = glob.glob(pattern)
                for file in temp_files:
                    if os.path.exists(file) and file != self.config.event.events_file_path:
                        os.remove(file)
                        cleaned_files.append(file)
            
            # 显示清理结果
            total_cleaned = len(cleaned_files) + len(cleaned_dirs)
            if total_cleaned > 0:
                print(f"🧹 已清理 {len(cleaned_files)} 个文件和 {len(cleaned_dirs)} 个目录:")
                if cleaned_files:
                    print("   文件:")
                    for file in cleaned_files[:10]:  # 最多显示10个
                        print(f"   - {file}")
                    if len(cleaned_files) > 10:
                        print(f"   ... 还有 {len(cleaned_files) - 10} 个文件")
                if cleaned_dirs:
                    print("   目录:")
                    for dir_path in cleaned_dirs[:5]:  # 最多显示5个
                        print(f"   - {dir_path}")
                    if len(cleaned_dirs) > 5:
                        print(f"   ... 还有 {len(cleaned_dirs) - 5} 个目录")
            else:
                print("ℹ️ 未找到需要清理的文件")
            
            return True
            
        except Exception as e:
            print(f"❌ 清理文件时发生错误: {e}")
            return False
    
    def ask_user_cleanup(self):
        """询问用户是否要清理之前的测试结果"""
        try:
            # 检查是否有之前的测试结果文件（报告与截图）
            html_files = glob.glob("埋点测试报告_*.html")
            screenshot_dir = self.config.screenshot.get_screenshot_dir()
            screenshot_files = []
            if os.path.exists(screenshot_dir):
                screenshot_files = glob.glob(os.path.join(screenshot_dir, "*.png"))
            
            total_files = len(html_files) + len(screenshot_files)
            
            if total_files == 0:
                print("[信息] 未发现之前的测试结果文件")
                return True
            
            # 展示检测到的历史文件数量，方便用户判断
            print(f"[发现] 发现 {total_files} 个之前的测试结果文件:")
            if html_files:
                print(f"   - HTML报告: {len(html_files)} 个")
            if screenshot_files:
                print(f"   - 截图文件: {len(screenshot_files)} 个")
            
            # 询问用户是否清理，支持 Y/YES/是 与 N/NO/否
            print("\n[询问] 是否要清除之前的测试结果文件?")
            print("   [Y] 是 - 清除所有之前的结果文件")
            print("   [N] 否 - 保留之前的文件，直接开始测试")
            
            while True:
                choice = input("\n请选择 (Y/N): ").strip().upper()
                if choice in ['Y', 'YES', '是']:
                    print("\n[清理] 开始清理之前的测试结果...")
                    return self.clean_previous_results()
                elif choice in ['N', 'NO', '否']:
                    print("\n[跳过] 跳过清理，保留之前的文件")
                    return True
                else:
                    print("[错误] 请输入 Y 或 N")
                    
        except KeyboardInterrupt:
            print("\n\n[取消] 用户取消操作")
            return False
        except Exception as e:
            print(f"[错误] 询问用户清理选项时发生错误: {e}")
            return False
    
    def get_framework_info(self):
        """获取框架信息"""
        return {
            'name': '埋点测试框架',
            'version': '1.0',
            'author': '埋点测试框架团队',
            'description': '结构化、框架化的Android应用埋点测试工具',
            'features': [
                '多格式日志支持',
                '自动截图功能', 
                'HTML报告生成',
                '实时进度监控',
                '模块化设计',
                '智能结果清理'
            ]
        }


def print_banner():
    """打印框架横幅"""
    banner = """
    ╔══════════════════════════════════════════════════════════════╗
    ║                     埋点测试框架 v1.0                        ║
    ║                 Burying Point Test Framework                 ║
    ║                                                              ║
    ║  🎯 结构化 • 框架化 • 自动化的埋点测试工具                   ║
    ║  📱 支持Android应用埋点监听和验证                            ║
    ║  📊 生成美观的HTML测试报告                                   ║
    ║  📸 自动截图记录埋点触发时刻                                 ║
    ╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """主函数"""
    print_banner()
    
    # 创建框架实例
    # 封装所有业务流程（配置—清理—加载—监听—报告）
    framework = BuryingPointTestFramework()
    
    # 显示框架信息
    # 在启动时输出框架能力，方便用户对齐预期
    info = framework.get_framework_info()
    print(f"📋 {info['name']} - {info['description']}")
    print(f"✨ 主要特性: {', '.join(info['features'])}")
    print()
    
    # 检查命令行参数
    # 优先使用命令行参数，其次使用默认路径（便于一键测试）
    events_file = "D:/events.xlsx"#配置测试文件
    if len(sys.argv) > 1:
        events_file = sys.argv[1]
        print(f"📁 使用指定的事件文件: {events_file}")
    else:
        # 使用默认路径
        default_path = "D:/events.xlsx"
        if os.path.exists(default_path):
            events_file = default_path
            print(f"📁 使用默认事件文件: {events_file}")
        else:
            print("⚠️  未找到默认事件文件，请确保events.xlsx文件存在")
            print("💡 使用方法: python main.py [events_file_path]")
    
    # 运行测试
    # 根据测试执行结果返回不同的退出码，便于CI/CD集成
    try:
        success = framework.run_test(events_file)
        
        if success:
            print("\n🎉 埋点测试框架执行完成！")
            sys.exit(0)
        else:
            print("\n❌ 埋点测试框架执行失败！")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n💥 框架执行异常: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
