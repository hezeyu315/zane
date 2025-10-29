#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
修复Windows控制台编码问题

在Windows系统上，默认的GBK编码无法显示emoji字符。
此脚本会设置正确的UTF-8编码。

使用方法：
    在运行测试前先运行此脚本，或在测试脚本开头导入此模块
"""

import sys
import io
import os


def fix_console_encoding():
    """修复控制台编码为UTF-8"""
    
    # 设置环境变量
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    
    # 重新配置标准输出和标准错误为UTF-8
    if sys.platform == 'win32':
        try:
            # 尝试设置控制台代码页为UTF-8
            os.system('chcp 65001 >nul 2>&1')
        except:
            pass
        
        # 重新包装stdout和stderr
        if hasattr(sys.stdout, 'buffer'):
            sys.stdout = io.TextIOWrapper(
                sys.stdout.buffer,
                encoding='utf-8',
                errors='replace',
                line_buffering=True
            )
        
        if hasattr(sys.stderr, 'buffer'):
            sys.stderr = io.TextIOWrapper(
                sys.stderr.buffer,
                encoding='utf-8',
                errors='replace',
                line_buffering=True
            )
    
    print("✅ 控制台编码已设置为UTF-8")


def safe_print(*args, **kwargs):
    """安全的打印函数，自动处理编码错误"""
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        # 如果出现编码错误，移除emoji并重试
        safe_args = []
        for arg in args:
            if isinstance(arg, str):
                # 移除emoji和特殊字符
                safe_arg = arg.encode('ascii', 'ignore').decode('ascii')
                safe_args.append(safe_arg)
            else:
                safe_args.append(arg)
        print(*safe_args, **kwargs)


# 自动执行修复
if __name__ == "__main__":
    fix_console_encoding()
else:
    # 作为模块导入时自动执行
    try:
        fix_console_encoding()
    except:
        pass
