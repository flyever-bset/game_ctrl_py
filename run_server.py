#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏控制器服务器启动脚本
"""

import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import main

if __name__ == "__main__":
    print("启动游戏控制器服务器...")
    print("按 Ctrl+C 退出程序")
    main() 