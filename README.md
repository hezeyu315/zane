# 埋点测试框架 v1.1

一个结构化、框架化的Android应用埋点测试工具，提供完整的埋点监听、错误日志捕获、统计、截图和报告生成功能。

## ✨ 主要特性

- 🎯 **多格式日志支持** - 支持Firebase EventLog、FA/FA-SVC、Unity等多种日志格式
- ⚠️ **错误日志监控** - 并发捕获APK运行时的错误日志（ERROR/FATAL级别）⭐新增
- 🔄 **并发监控** - 埋点监听和错误日志同时运行，互不干扰 ⭐新增
- 📸 **自动截图功能** - 在检测到埋点时自动截图记录
- 📊 **美观HTML报告** - 生成响应式、交互式的测试报告
- 📁 **时间戳目录** - 每次测试结果独立保存到带时间戳的文件夹 ⭐新增
- 🧹 **一键清理** - 清理测试数据时同时清理错误日志 ⭐新增
- 🏗️ **模块化设计** - 清晰的架构，易于维护和扩展
- ⚙️ **灵活配置** - 支持多种配置选项和自定义设置
- 🛡️ **优雅错误处理** - 完善的异常处理和用户友好的错误提示

## 📁 项目结构

```
埋点测试框架/
├── __init__.py                 # 包初始化文件
├── config.py                   # 配置管理模块
├── adb_manager.py             # ADB操作管理模块
├── log_parser.py              # 日志解析模块
├── error_monitor.py           # 错误日志监控模块 ⭐新增
├── screenshot_manager.py      # 截图管理模块
├── report_generator.py        # 报告生成模块
├── event_listener.py          # 事件监听器模块
├── main.py                    # 主应用入口
├── fix_encoding.py            # Windows编码修复工具
├── requirements.txt           # 依赖包列表
├── sample_events.xlsx         # 示例事件文件
└── README.md                  # 项目说明文档
```

## 🚀 快速开始

### 1. 环境准备

**系统要求:**
- Python 3.7+
- Android设备或模拟器
- ADB工具已安装并配置

**安装依赖:**
```bash
pip install -r requirements.txt
```

### 2. 准备事件文件

创建一个Excel文件（如 `events.xlsx`），包含以下列：
- `event_name`: 需要测试的埋点事件名称

示例：
| event_name |
|------------|
| user_login |
| page_view  |
| button_click |

### 3. 连接Android设备

确保设备已连接并开启USB调试：
```bash
adb devices
```

### 4. 运行测试

**方法一：直接运行主脚本**
```bash
python main.py events.xlsx
```

**方法二：作为Python包使用**
```python
from 埋点测试框架 import BuryingPointTestFramework

framework = BuryingPointTestFramework()
framework.run_test("events.xlsx")
```

### 5. 查看结果

测试完成后会自动生成：
- **HTML测试报告**（自动在浏览器中打开）
  - 位置：`埋点测试报告_YYYYMMDD_HHMMSS.html`
  - 内容：埋点统计、参数详情、截图展示、错误日志摘要
- **截图文件夹**（包含所有埋点触发时的截图）
  - 位置：`screenshots/`
- **错误日志文件** ⭐新增
  - 位置：`D:/test_results/test_YYYYMMDD_HHMMSS/error_logs.txt`
  - 内容：测试期间捕获的所有ERROR和FATAL级别日志

## 📖 详细使用说明

### 配置选项

框架支持多种配置选项，可以通过修改 `config.py` 或在代码中动态配置：

```python
from 埋点测试框架 import get_config

config = get_config()

# 配置截图功能
config.screenshot.enabled = True
config.screenshot.directory = "my_screenshots"

# 配置报告生成
config.report.auto_open_browser = True

# 配置事件文件
config.event.events_file_path = "my_events.xlsx"
config.event.auto_stop_when_complete = True

# 配置错误日志监控 ⭐新增
config.error_monitor.enabled = True  # 启用错误监控
config.error_monitor.priority = "E"  # 捕获ERROR级别
config.error_monitor.include_fatal = True  # 同时捕获FATAL
config.error_monitor.output_dir = "D:/test_results"  # 输出目录
config.error_monitor.tags = ["AndroidRuntime", "System.err"]  # 指定Tag（可选）
```

### 支持的日志格式

1. **Firebase EventLog格式**
   ```
   [EventLog]:Firebase:event_name:key=value,key=value
   ```

2. **FA日志格式**
   ```
   FA: event_name occurred
   ```

3. **FA-SVC日志格式**
   ```
   FA-SVC: event_name triggered
   ```

4. **Unity日志格式**
   ```
   Unity: EventLog event_name
   ```

### 高级用法

**自定义事件回调:**
```python
def on_event_found(event, is_first_time):
    print(f"发现事件: {event.event_name}")
    if event.parameters:
        print(f"参数: {event.parameters}")

framework = BuryingPointTestFramework()
framework.event_listener.on_event_found = on_event_found
framework.run_test("events.xlsx")
```

**获取实时状态:**
```python
status = framework.event_listener.get_listening_status()
print(f"已发现: {status['found_events_count']}/{status['target_events_count']}")
print(f"覆盖率: {status['coverage_rate']:.1f}%")
```

## 🔧 模块说明

### Config (配置管理)
- 统一管理所有配置项
- 支持单例模式，全局配置一致性
- 提供配置验证和默认值设置

### ADBManager (ADB操作管理)
- 封装所有ADB相关操作
- 设备连接检查和状态监控
- logcat监听和截图功能

### LogParser (日志解析)
- 多格式日志解析支持
- 参数提取和类型转换
- 事件统计和去重处理

### ErrorMonitor (错误日志监控) ⭐新增
- 独立的错误日志捕获进程
- 支持ERROR和FATAL级别过滤
- 自动导出到带时间戳的目录
- 与埋点监听并发运行，互不干扰

### ScreenshotManager (截图管理)
- 自动截图触发和文件管理
- 截图记录和历史追踪
- 文件清理和统计功能

### ReportGenerator (报告生成)
- 美观的HTML报告生成
- 响应式设计，支持移动端查看
- 丰富的统计图表和详细信息
- 集成错误日志摘要显示

### EventListener (事件监听器)
- 核心监听逻辑协调
- 实时进度跟踪和用户交互
- 优雅的启动和停止机制
- 自动管理错误监控生命周期

## 🎨 报告预览

生成的HTML报告包含：
- 📊 测试统计概览（覆盖率、触发次数等）
- 📈 可视化进度条
- ✅ 已发现埋点详情（含参数和截图）
- ❌ 未发现埋点列表
- 📸 截图展示和链接
- ⚠️ 错误日志摘要（前5条）⭐新增

## 🔄 并发监控机制

### 架构说明

框架支持**埋点监听**和**错误日志监控**同时运行：

```
EventListener (事件监听器)
    ├─ 埋点监听模块
    │   ├─ ADB进程: logcat -s FA FA-SVC Unity
    │   ├─ 处理线程: 解析埋点事件
    │   └─ 输出: HTML报告 + 截图
    │
    └─ 错误监控模块
        ├─ ADB进程: logcat *:E *:F
        ├─ 处理线程: 捕获错误日志
        └─ 输出: error_logs.txt
```

### 特点

- ✅ **独立进程**：两个logcat进程互不干扰
- ✅ **并发运行**：同时捕获埋点和错误日志
- ✅ **数据隔离**：分别存储和管理
- ✅ **自动管理**：统一启动、停止、导出

### 使用示例

```python
# 默认情况下，错误监控会自动启动
listener = EventListener()
listener.load_events_from_file("events.xlsx")
listener.start_listening()  # 同时启动埋点监听和错误监控

# 查看实时状态
status = listener.get_listening_status()
print(f"埋点: {status['found_events_count']}/{status['target_events_count']}")
print(f"错误: {status['error_logs_captured']} 条")

# 停止监听（自动导出错误日志）
listener.stop_listening()
```

## 🛠️ 故障排除

### 常见问题

**1. 设备连接问题**
```bash
# 检查设备连接
adb devices

# 重启ADB服务
adb kill-server
adb start-server
```

**2. 权限问题**
- 确保设备已开启USB调试
- 检查开发者选项中的相关权限

**3. 日志级别问题**
- 框架会自动设置日志级别为VERBOSE
- 如果仍无法捕获日志，请检查应用的日志输出设置

**4. Excel文件读取问题**
- 确保Excel文件格式正确
- 检查 `event_name` 列是否存在
- 确保文件路径正确且有读取权限

### 调试模式

可以通过修改配置启用更详细的调试信息：
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🤝 贡献指南

欢迎提交Issue和Pull Request来改进这个框架！

### 开发环境设置
1. Fork本项目
2. 创建特性分支
3. 提交更改
4. 创建Pull Request

### 代码规范
- 遵循PEP 8代码风格
- 添加适当的文档字符串
- 编写单元测试
- 保持模块化设计原则

## 📄 许可证

本项目采用MIT许可证 - 详见LICENSE文件

## 📞 支持

如果您在使用过程中遇到问题或有改进建议，请：
1. 查看本README文档
2. 搜索已有的Issues
3. 创建新的Issue描述问题

## 🔄 更新日志

### v1.1.0 (2025-10-29)
- ⭐ **新增错误日志监控功能**
  - 并发捕获ERROR和FATAL级别日志
  - 自动导出到带时间戳的目录
  - 与埋点监听同时运行，互不干扰
- 📁 **时间戳目录管理**
  - 每次测试结果独立保存
  - 格式：`D:/test_results/test_YYYYMMDD_HHMMSS/`
- 🧹 **增强清理功能**
  - 一键清理测试数据和错误日志
  - 支持批量清理历史测试目录
- 🔧 **Windows编码修复**
  - 自动处理控制台编码问题
  - 完美支持emoji和中文显示
- 📊 **报告增强**
  - HTML报告中显示错误日志摘要
  - 提供错误日志文件链接

### v1.0.0 (2025-09-15)
- ✨ 初始版本发布
- 🎯 支持多种日志格式解析
- 📸 自动截图功能
- 📊 HTML报告生成
- 🏗️ 模块化架构设计

---

**埋点测试框架** - 让埋点测试更简单、更高效！ 🚀
