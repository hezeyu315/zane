#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
报告生成模块

负责生成埋点测试的HTML报告，包括：
- 美观的HTML报告生成
- 测试统计信息展示
- 截图展示和链接
- 参数详情表格
- 自动浏览器打开

作者: 埋点测试框架
创建时间: 2025-09-15
"""

import os
import webbrowser
from datetime import datetime
from typing import Dict, Any, List, Set
from pathlib import Path

try:
    # 尝试相对导入
    from .config import get_config
    from .log_parser import EventStatistics
    from .screenshot_manager import ScreenshotManager, ScreenshotRecord
except ImportError:
    # 如果相对导入失败，使用绝对导入
    from config import get_config
    from log_parser import EventStatistics
    from screenshot_manager import ScreenshotManager, ScreenshotRecord


class ReportGenerator:
    """报告生成器"""
    
    def __init__(self, screenshot_manager: ScreenshotManager = None):
        # 读取全局配置（单例），用于控制报告文件名、是否自动打开浏览器等
        self.config = get_config()
        # 注入截图管理器以便在报告中展示截图信息
        self.screenshot_manager = screenshot_manager
    
    def generate_html_report(
        self, 
        target_events: List[str], 
        statistics: EventStatistics,
        test_start_time: datetime,
        test_end_time: datetime = None
    ) -> str:
        """
        生成HTML测试报告
        
        Args:
            target_events: 目标事件列表
            statistics: 事件统计信息
            test_start_time: 测试开始时间
            test_end_time: 测试结束时间，默认为当前时间
            
        Returns:
            str: 生成的报告文件路径
        """
        # 若未显式传入结束时间，默认取当前时间
        if test_end_time is None:
            test_end_time = datetime.now()
        
        # 统计概览：已发现、未发现、覆盖率
        found_events = statistics.get_found_events()
        missing_events = set(target_events) - found_events
        coverage_rate = statistics.get_coverage_rate(len(target_events))
        
        # 生成HTML内容
        # 将各个版块拼接：头部、统计卡片、进度、详情、未发现、底部
        html_content = self._generate_html_content(
            target_events, found_events, missing_events, statistics,
            test_start_time, test_end_time, coverage_rate
        )
        
        # 保存报告文件
        # 使用配置化的文件名格式进行保存
        report_filename = self._generate_report_filename()
        try:
            with open(report_filename, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            print(f"✅ HTML报告已生成: {report_filename}")
            
            # 自动在浏览器中打开
            # 受配置项 report.auto_open_browser 控制
            if self.config.report.auto_open_browser:
                self._open_report_in_browser(report_filename)
            
            return report_filename
            
        except Exception as e:
            print(f"❌ 生成HTML报告失败: {e}")
            return ""
    
    def _generate_html_content(
        self,
        target_events: List[str],
        found_events: Set[str],
        missing_events: Set[str],
        statistics: EventStatistics,
        test_start_time: datetime,
        test_end_time: datetime,
        coverage_rate: float
    ) -> str:
        """生成HTML内容"""
        
        # 计算用时与触发次数等核心指标
        test_duration = test_end_time - test_start_time
        total_triggers = statistics.get_total_triggers()
        
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>埋点测试报告</title>
    <style>
        {self._get_css_styles()}
    </style>
</head>
<body>
    <div class="container">
        {self._generate_header_section(test_start_time, test_end_time, test_duration)}
        {self._generate_stats_section(found_events, missing_events, total_triggers, coverage_rate)}
        {self._generate_progress_section(found_events, target_events, coverage_rate)}
        {self._generate_found_events_section(found_events, statistics)}
        {self._generate_missing_events_section(missing_events)}
        {self._generate_footer_section()}
    </div>
    <script>
        {self._get_javascript_code()}
    </script>
</body>
</html>
"""
        return html_content
    
    def _get_css_styles(self) -> str:
        """获取CSS样式"""
        # 统一内联样式，确保报告可独立打开查看
        return """
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f5f7fa; color: #333; line-height: 1.6; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 30px; text-align: center; }
        .header h1 { font-size: 2.5em; margin-bottom: 10px; }
        .header p { font-size: 1.2em; opacity: 0.9; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px; }
        .stat-card { background: white; padding: 25px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); text-align: center; }
        .stat-number { font-size: 2.5em; font-weight: bold; margin-bottom: 10px; }
        .stat-label { color: #666; font-size: 1.1em; }
        .success { color: #10b981; }
        .warning { color: #f59e0b; }
        .error { color: #ef4444; }
        .info { color: #3b82f6; }
        .section { background: white; margin-bottom: 30px; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 6px rgba(0,0,0,0.1); }
        .section-header { background: #f8fafc; padding: 20px; border-bottom: 1px solid #e2e8f0; }
        .section-header h2 { color: #1e293b; font-size: 1.5em; }
        .section-content { padding: 20px; }
        .event-item { border: 1px solid #e2e8f0; border-radius: 8px; margin-bottom: 15px; overflow: hidden; }
        .event-header { background: #f8fafc; padding: 15px; display: flex; justify-content: space-between; align-items: center; cursor: pointer; transition: background-color 0.2s ease; }
        .event-header:hover { background: #f1f5f9; }
        .event-name { font-weight: bold; color: #1e293b; }
        .event-meta { font-size: 0.9em; color: #64748b; }
        .event-details { padding: 15px; background: #fafbfc; display: none; }
        .event-details.expanded { display: block; }
        .toggle-icon { font-size: 1.2em; color: #64748b; transition: transform 0.2s ease; }
        .toggle-icon.expanded { transform: rotate(90deg); }
        .param-table { width: 100%; border-collapse: collapse; margin-top: 10px; }
        .param-table th, .param-table td { padding: 8px 12px; text-align: left; border-bottom: 1px solid #e2e8f0; }
        .param-table th { background: #f1f5f9; font-weight: 600; }
        .badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 0.8em; font-weight: 500; }
        .badge-success { background: #dcfce7; color: #166534; }
        .badge-info { background: #dbeafe; color: #1e40af; }
        .progress-bar { width: 100%; height: 20px; background: #e2e8f0; border-radius: 10px; overflow: hidden; margin: 10px 0; }
        .progress-fill { height: 100%; background: linear-gradient(90deg, #10b981, #059669); transition: width 0.3s ease; }
        .missing-events { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
        .missing-event { background: #fef2f2; border: 1px solid #fecaca; padding: 10px; border-radius: 6px; color: #991b1b; }
        .screenshot-section { margin-top: 15px; }
        .screenshot-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 15px; margin-top: 10px; }
        .screenshot-item { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; transition: transform 0.2s ease, box-shadow 0.2s ease; }
        .screenshot-item:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
        .screenshot-header { display: flex; align-items: center; margin-bottom: 10px; }
        .screenshot-icon { font-size: 1.2em; margin-right: 8px; }
        .screenshot-info { flex: 1; }
        .screenshot-time { font-weight: 600; color: #1e293b; }
        .screenshot-count { font-size: 0.9em; color: #64748b; }
        .screenshot-link { display: inline-block; margin-top: 8px; padding: 6px 12px; background: #3b82f6; color: white; text-decoration: none; border-radius: 4px; font-size: 0.9em; transition: background 0.2s ease; }
        .screenshot-link:hover { background: #2563eb; }
        .screenshot-filename { font-size: 0.8em; color: #64748b; margin-top: 4px; word-break: break-all; }
        .footer { text-align: center; padding: 20px; color: #64748b; font-size: 0.9em; }
        """
    
    def _get_javascript_code(self) -> str:
        """获取JavaScript代码"""
        # 将JavaScript代码分离到独立方法中，避免IDE解析问题
        js_code = """
        function toggleEventDetails(eventId) {
            var details = document.getElementById('details-' + eventId);
            var icon = document.getElementById('icon-' + eventId);
            
            if (details.classList.contains('expanded')) {
                details.classList.remove('expanded');
                icon.classList.remove('expanded');
                icon.textContent = '▶';
            } else {
                details.classList.add('expanded');
                icon.classList.add('expanded');
                icon.textContent = '▼';
            }
        }
        
        // 全部展开/收起功能
        function toggleAllEvents(expand) {
            var allDetails = document.querySelectorAll('.event-details');
            var allIcons = document.querySelectorAll('.toggle-icon');
            
            allDetails.forEach(function(details) {
                if (expand) {
                    details.classList.add('expanded');
                } else {
                    details.classList.remove('expanded');
                }
            });
            
            allIcons.forEach(function(icon) {
                if (expand) {
                    icon.classList.add('expanded');
                    icon.textContent = '▼';
                } else {
                    icon.classList.remove('expanded');
                    icon.textContent = '▶';
                }
            });
        }
        """
        return js_code.strip()
    
    def _generate_header_section(self, test_start_time: datetime, test_end_time: datetime, test_duration) -> str:
        """生成报告头部"""
        # 显示测试的起止时间与总时长
        return f"""
        <div class="header">
            <h1>📊 埋点测试报告</h1>
            <p>测试时间: {test_start_time.strftime('%Y-%m-%d %H:%M:%S')} - {test_end_time.strftime('%H:%M:%S')}</p>
            <p>测试时长: {str(test_duration).split('.')[0]}</p>
        </div>
        """
    
    def _generate_stats_section(self, found_events: Set[str], missing_events: Set[str], total_triggers: int, coverage_rate: float) -> str:
        """生成统计卡片区域"""
        # 根据覆盖率选择不同的颜色样式
        coverage_class = 'success' if coverage_rate >= 80 else 'warning' if coverage_rate >= 60 else 'error'
        
        return f"""
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-number success">{len(found_events)}</div>
                <div class="stat-label">已发现埋点</div>
            </div>
            <div class="stat-card">
                <div class="stat-number error">{len(missing_events)}</div>
                <div class="stat-label">未发现埋点</div>
            </div>
            <div class="stat-card">
                <div class="stat-number info">{total_triggers}</div>
                <div class="stat-label">总触发次数</div>
            </div>
            <div class="stat-card">
                <div class="stat-number {coverage_class}">{coverage_rate:.1f}%</div>
                <div class="stat-label">覆盖率</div>
            </div>
        </div>
        """
    
    def _generate_progress_section(self, found_events: Set[str], target_events: List[str], coverage_rate: float) -> str:
        """生成进度条区域"""
        # 用简单进度条可视化覆盖率
        return f"""
        <div class="section">
            <div class="section-header">
                <h2>📈 测试进度</h2>
            </div>
            <div class="section-content">
                <div class="progress-bar">
                    <div class="progress-fill" style="width: {coverage_rate}%"></div>
                </div>
                <p>已完成 {len(found_events)}/{len(target_events)} 个埋点测试</p>
            </div>
        </div>
        """
    
    def _generate_found_events_section(self, found_events: Set[str], statistics: EventStatistics) -> str:
        """生成已发现埋点区域"""
        # 若为空则跳过整个区块，避免报告过长
        if not found_events:
            return ""
        
        content = """
        <div class="section">
            <div class="section-header">
                <h2>✅ 已发现埋点详情</h2>
                <div style="margin-top: 10px;">
                    <button onclick="toggleAllEvents(true)" style="margin-right: 10px; padding: 5px 10px; background: #3b82f6; color: white; border: none; border-radius: 4px; cursor: pointer;">全部展开</button>
                    <button onclick="toggleAllEvents(false)" style="padding: 5px 10px; background: #6b7280; color: white; border: none; border-radius: 4px; cursor: pointer;">全部收起</button>
                </div>
            </div>
            <div class="section-content">
        """
        
        for event in sorted(found_events):
            details = statistics.event_details.get(event, {})
            trigger_count = statistics.get_event_count(event)
            log_type = details.get('log_type', 'Unknown')
            first_seen = details.get('first_seen', 'N/A')
            last_seen = details.get('last_seen', 'N/A')
            parameters = details.get('parameters', [])
            
            # 生成唯一的事件ID（用于JavaScript交互）
            event_id = event.replace(' ', '_').replace('-', '_').replace('.', '_').replace(':', '_').replace('(', '_').replace(')', '_')
            
            content += f"""
                <div class="event-item">
                    <div class="event-header" onclick="toggleEventDetails('{event_id}')">
                        <div>
                            <span class="event-name">{event}</span>
                            <span class="badge badge-success">触发{trigger_count}次</span>
                            <span class="badge badge-info">{log_type}</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 15px;">
                            <div class="event-meta">
                                首次: {first_seen} | 最后: {last_seen}
                            </div>
                            <span class="toggle-icon" id="icon-{event_id}">▶</span>
                        </div>
                    </div>
            """
            
            # 开始详细信息区域（默认隐藏）
            content += f'<div class="event-details" id="details-{event_id}">'
            
            # 添加参数信息（若存在）
            if parameters:
                content += """
                    <strong>参数信息:</strong>
                    <table class="param-table">
                        <thead>
                            <tr><th>参数名</th><th>参数值</th></tr>
                        </thead>
                        <tbody>
                """
                for param_set in parameters:
                    for key, value in param_set.items():
                        content += f"                            <tr><td>{key}</td><td>{value}</td></tr>\n"
                
                content += """                        </tbody>
                    </table>
                """
            
            # 添加截图信息（若注入了截图管理器且存在成功的截图）
            if self.screenshot_manager:
                screenshots = self.screenshot_manager.get_screenshots_for_event(event)
                successful_screenshots = [s for s in screenshots if s.success]
                
                if successful_screenshots:
                    content += """
                    <div class="screenshot-section" style="margin-top: 15px;">
                        <strong>📸 截图记录:</strong>
                        <div class="screenshot-grid">
                    """
                    for screenshot in successful_screenshots:
                        filename = os.path.basename(screenshot.file_path)
                        content += f"""                            <div class="screenshot-item">
                                <div class="screenshot-header">
                                    <span class="screenshot-icon">📷</span>
                                    <div class="screenshot-info">
                                        <div class="screenshot-time">{screenshot.timestamp}</div>
                                        <div class="screenshot-count">第 {screenshot.trigger_count} 次触发</div>
                                    </div>
                                </div>
                                <a href="{screenshot.file_path}" class="screenshot-link" target="_blank">查看截图</a>
                                <div class="screenshot-filename">{filename}</div>
                            </div>
"""
                    
                    content += """                        </div>
                    </div>
                    """
            
            # 结束详细信息区域
            content += "</div>"  # 关闭 event-details
            content += "</div>"  # 关闭 event-item
        
        content += """
            </div>
        </div>
        """
        
        return content
    
    def _generate_missing_events_section(self, missing_events: Set[str]) -> str:
        """生成未发现埋点区域"""
        # 若全部发现则无需展示该区块
        if not missing_events:
            return ""
        
        content = f"""
        <div class="section">
            <div class="section-header">
                <h2>❌ 未发现埋点 ({len(missing_events)}个)</h2>
            </div>
            <div class="section-content">
                <div class="missing-events">
        """
        
        for event in sorted(missing_events):
            content += f'<div class="missing-event">{event}</div>'
        
        content += """
                </div>
            </div>
        </div>
        """
        
        return content
    
    def _generate_footer_section(self) -> str:
        """生成报告底部"""
        # 展示报告生成时间与版本信息
        return f"""
        <div class="footer">
            <p>报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            <p>埋点测试框架 v1.0 - 自动化埋点测试工具</p>
        </div>
        """
    
    def _generate_report_filename(self) -> str:
        """生成报告文件名"""
        # 使用配置中的时间戳格式与文件名模板
        timestamp = datetime.now().strftime(self.config.report.timestamp_format)
        return self.config.report.filename_format.format(timestamp=timestamp)
    
    def _open_report_in_browser(self, report_filename: str) -> None:
        """在浏览器中打开报告"""
        try:
            # 转换为绝对路径并交给默认浏览器打开
            report_path = os.path.abspath(report_filename)
            webbrowser.open(f'file://{report_path}')
            print(f"🌐 报告已在浏览器中打开")
        except Exception as e:
            print(f"⚠️ 无法在浏览器中打开报告: {e}")
    
    def generate_text_summary(self, target_events: List[str], statistics: EventStatistics) -> str:
        """生成文本格式的测试摘要"""
        # 控制台摘要用于快速回顾本轮测试结果
        found_events = statistics.get_found_events()
        missing_events = set(target_events) - found_events
        coverage_rate = statistics.get_coverage_rate(len(target_events))
        total_triggers = statistics.get_total_triggers()
        
        summary = f"""
埋点测试结果摘要
{'=' * 50}
✅ 已发现埋点: {len(found_events)}/{len(target_events)}
❌ 未发现埋点: {len(missing_events)}个
📊 覆盖率: {coverage_rate:.1f}%
🔥 总触发次数: {total_triggers}

已发现的埋点:
{'-' * 30}
"""
        
        if found_events:
            for event in sorted(found_events):
                trigger_count = statistics.get_event_count(event)
                summary += f"• {event} (触发{trigger_count}次)\n"
        else:
            summary += "无\n"
        
        if missing_events:
            summary += f"""
未发现的埋点:
{'-' * 30}
"""
            for event in sorted(missing_events):
                summary += f"• {event}\n"
        
        return summary.strip()
