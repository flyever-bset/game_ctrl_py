#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
网络连接测试工具
"""

import socket
import threading
import time
import subprocess
import platform

def get_local_ip():
    """获取本机IP地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except:
        return "127.0.0.1"

def get_network_interfaces():
    """获取网络接口信息"""
    interfaces = []
    try:
        if platform.system() == "Darwin":  # macOS
            result = subprocess.run(['ifconfig'], capture_output=True, text=True)
            if result.returncode == 0:
                lines = result.stdout.split('\n')
                current_interface = None
                for line in lines:
                    if ':' in line and not line.startswith('\t'):
                        current_interface = line.split(':')[0]
                    elif 'inet ' in line and current_interface:
                        parts = line.strip().split()
                        if len(parts) >= 2:
                            ip = parts[1]
                            if ip != '127.0.0.1' and not ip.startswith('169.254'):
                                interfaces.append((ip, current_interface))
    except Exception as e:
        print(f"获取网络接口失败: {e}")
    
    return interfaces

def test_port(host, port, timeout=2):
    """测试端口是否开放"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host, port))
        sock.close()
        return result == 0
    except:
        return False

def test_server_connection(host, port):
    """测试服务器连接"""
    print(f"测试连接到 {host}:{port}")
    
    # 测试端口是否开放
    if test_port(host, port):
        print(f"✅ 端口 {port} 开放")
        
        # 尝试建立连接
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((host, port))
            print(f"✅ 成功连接到 {host}:{port}")
            sock.close()
            return True
        except Exception as e:
            print(f"❌ 连接失败: {e}")
            return False
    else:
        print(f"❌ 端口 {port} 关闭或不可达")
        return False

def main():
    print("=== 网络连接测试工具 ===\n")
    
    # 获取本机IP
    local_ip = get_local_ip()
    print(f"本机IP地址: {local_ip}")
    
    # 获取网络接口
    interfaces = get_network_interfaces()
    if interfaces:
        print("\n网络接口:")
        for ip, interface in interfaces:
            print(f"  {ip} ({interface})")
    
    print("\n=== 连接测试 ===")
    
    # 测试本地连接
    print("\n1. 测试本地连接:")
    test_server_connection("127.0.0.1", 8888)
    test_server_connection("localhost", 8888)
    
    # 测试局域网连接
    print(f"\n2. 测试局域网连接 ({local_ip}):")
    test_server_connection(local_ip, 8888)
    
    # 测试其他网络接口
    if interfaces:
        print("\n3. 测试其他网络接口:")
        for ip, interface in interfaces:
            if ip != local_ip:
                print(f"\n测试 {interface} ({ip}):")
                test_server_connection(ip, 8888)
    
    print("\n=== 防火墙检查 ===")
    
    # 检查防火墙状态
    if platform.system() == "Darwin":  # macOS
        print("\n检查macOS防火墙:")
        try:
            result = subprocess.run(['sudo', 'pfctl', '-s', 'info'], capture_output=True, text=True)
            if result.returncode == 0:
                print("防火墙状态:")
                print(result.stdout)
            else:
                print("无法获取防火墙状态")
        except:
            print("需要管理员权限检查防火墙")
    
    print("\n=== 建议 ===")
    print("1. 确保游戏控制器服务器已启动")
    print("2. 检查防火墙是否允许端口8888的TCP连接")
    print("3. 确保客户端和服务器在同一网络")
    print("4. 如果使用路由器，检查端口转发设置")
    
    print(f"\n客户端连接地址: {local_ip}:8888")

if __name__ == "__main__":
    main() 