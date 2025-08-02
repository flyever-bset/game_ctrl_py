import socket
import threading
import time
from typing import Dict, List, Optional

class GameController:
    def __init__(self, response_callback=None):
        self.server_socket = None
        self.clients: Dict[str, socket.socket] = {}
        self.server_running = False
        self.server_thread = None
        self.client_threads: Dict[str, threading.Thread] = {}
        self.response_callback = response_callback  # 添加回调函数
        
    def start_server(self, host: str, port: int) -> bool:
        """启动TCP服务器"""
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind((host, port))
            self.server_socket.listen(5)
            self.server_running = True
            
            self.server_thread = threading.Thread(target=self._accept_clients)
            self.server_thread.daemon = True
            self.server_thread.start()
            
            return True
        except Exception as e:
            print(f"启动服务器失败: {e}")
            return False
    
    def stop_server(self):
        """停止TCP服务器"""
        self.server_running = False
        
        # 关闭所有客户端连接
        for client_id, client_socket in self.clients.items():
            try:
                client_socket.close()
            except:
                pass
        self.clients.clear()
        
        # 关闭服务器socket
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
    
    def _accept_clients(self):
        """接受客户端连接的线程函数"""
        while self.server_running:
            try:
                client_socket, address = self.server_socket.accept()
                client_id = f"{address[0]}:{address[1]}"
                
                print(f"DEBUG: 新客户端连接 - 地址: {address}, 客户端ID: {client_id}")  # 调试信息
                
                self.clients[client_id] = client_socket
                
                # 启动客户端处理线程
                client_thread = threading.Thread(
                    target=self._handle_client, 
                    args=(client_id, client_socket)
                )
                client_thread.daemon = True
                client_thread.start()
                self.client_threads[client_id] = client_thread
                
                print(f"客户端 {client_id} 已连接")
                
                # 通知GUI客户端连接
                if self.response_callback:
                    self.response_callback(client_id, connected=True)
                
            except Exception as e:
                if self.server_running:
                    print(f"接受客户端连接时出错: {e}")
    
    def _handle_client(self, client_id: str, client_socket: socket.socket):
        """处理客户端数据的线程函数"""
        try:
            while self.server_running and client_id in self.clients:
                data = client_socket.recv(1024)
                if not data:
                    break
                
                # 处理接收到的数据
                self._process_received_data(client_id, data)
                
        except Exception as e:
            print(f"处理客户端 {client_id} 数据时出错: {e}")
        finally:
            self._remove_client(client_id)
    
    def _remove_client(self, client_id: str):
        """移除客户端连接"""
        if client_id in self.clients:
            try:
                self.clients[client_id].close()
            except:
                pass
            del self.clients[client_id]
        
        if client_id in self.client_threads:
            del self.client_threads[client_id]
        
        print(f"客户端 {client_id} 已断开连接")
        
        # 通知GUI客户端断开连接
        if self.response_callback:
            self.response_callback(client_id, connected=False)
    
    def _process_received_data(self, client_id: str, data: bytes):
        """处理接收到的数据"""
        try:
            # 解析协议数据
            if len(data) >= 3 and data[0] == 0x8A and data[-1] == 0x55:
                data_length = data[1]
                command_id = data[2]
                command_type = data[3]
                
                print(f"收到来自 {client_id} 的数据: ID={command_id:02X}, 类型={command_type:02X}")
                
                # 生成接收数据的十六进制字符串
                hex_received = ' '.join([f'{b:02X}' for b in data])
                print(f"📥 接收数据: {hex_received}")
                
                # 通知GUI收到数据（包含hex数据）
                if self.response_callback:
                    self.response_callback(client_id, command_id, command_type, data[4:-2] if len(data) > 6 else None, hex_received=hex_received, raw_data=data)
                
                # 只对指令请求（command_type == 0x01）发送响应
                # 对指令响应（command_type == 0x02）不再发送响应，避免无限循环
                if command_type == 0x01:
                    # 根据指令ID处理不同的响应
                    if command_id == 0x01:  # 获取下位机ID
                        self._send_device_id_response(client_id)
                    elif command_id == 0x02:  # 投币命令
                        self._send_coin_response(client_id, data[4] if len(data) > 4 else 0)
                    elif command_id == 0x03:  # 摇杆指令
                        self._send_joystick_response(client_id)
                    elif command_id == 0x05:  # 查询礼品输入
                        self._send_gift_response(client_id)
                    elif command_id == 0x08:  # 长按按键
                        self._send_long_press_response(client_id)
                    elif command_id == 0x09:  # 单击按键
                        self._send_click_response(client_id)
                    elif command_id == 0x0A:  # 结算指令
                        self._send_settlement_response(client_id)
                    elif command_id == 0x06:  # 套牛模式开始
                        self._send_cow_mode_start_response(client_id)
                    elif command_id == 0x07:  # 套牛模式故障清除
                        self._send_cow_mode_clear_response(client_id)
                    elif command_id == 0x0B:  # 套牛模式请求礼品
                        self._send_cow_gift_response(client_id)
                elif command_type == 0x02:
                    # 这是下位机的响应，不需要再发送响应，只记录日志
                    print(f"收到来自 {client_id} 的响应确认: 指令ID={command_id:02X}")
                    
        except Exception as e:
            print(f"处理数据时出错: {e}")
    
    def _calculate_checksum(self, data: List[int]) -> int:
        """计算校验和"""
        return sum(data) & 0xFF
    
    def _send_device_id_response(self, client_id: str):
        """发送设备ID响应"""
        if client_id not in self.clients:
            return
            
        # 模拟7位设备ID: F4 06 01 55 70 62 05
        device_id = [0xF4, 0x06, 0x01, 0x55, 0x70, 0x62, 0x05]
        data = [0x8A, 0x0A, 0x01, 0x02] + device_id
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_coin_response(self, client_id: str, coin_count: int):
        """发送投币响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x04, 0x02, 0x02, coin_count]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_joystick_response(self, client_id: str):
        """发送摇杆响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x03, 0x03, 0x02]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_gift_response(self, client_id: str):
        """发送礼品响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x04, 0x05, 0x02, 0x01]  # 返回1个礼品
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_long_press_response(self, client_id: str):
        """发送长按按键响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x03, 0x08, 0x02]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_click_response(self, client_id: str):
        """发送单击按键响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x03, 0x09, 0x02]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_settlement_response(self, client_id: str):
        """发送结算响应"""
        if client_id not in self.clients:
            return
        
        # 模拟退币响应：8A 07 0A 03 00 00 00 XX 校验和 55
        # 类型为03，最后一个字节XX为退币数量
        import random
        coin_count = random.randint(0, 5)  # 随机返回0-5个币用于测试
        
        data = [0x8A, 0x07, 0x0A, 0x03, 0x00, 0x00, 0x00, coin_count]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
            print(f"发送退币响应: 退币数量={coin_count}")
        except:
            pass
    
    def _send_cow_mode_start_response(self, client_id: str):
        """发送套牛模式开始响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x03, 0x06, 0x02]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_cow_mode_clear_response(self, client_id: str):
        """发送套牛模式故障清除响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x03, 0x07, 0x02]
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def _send_cow_gift_response(self, client_id: str):
        """发送套牛模式礼品响应"""
        if client_id not in self.clients:
            return
            
        data = [0x8A, 0x04, 0x0B, 0x02, 0x01]  # 1号杆有礼品
        checksum = self._calculate_checksum(data[1:])
        data.append(checksum)
        data.append(0x55)
        
        try:
            self.clients[client_id].send(bytes(data))
        except:
            pass
    
    def send_command(self, client_id: str, command_id: int, command_type: int, data: List[int] = None):
        """发送指令到指定客户端"""
        if client_id not in self.clients:
            return False
            
        try:
            # 构建协议数据
            protocol_data = [0x8A, 0x00, command_id, command_type]
            
            if data:
                protocol_data.extend(data)
            
            # 更新数据长度（不包括开始码）
            protocol_data[1] = len(protocol_data) - 1
            
            # 计算校验和（数据2+数据3+...数据N的累加和）
            checksum = self._calculate_checksum(protocol_data[1:])
            protocol_data.append(checksum)
            protocol_data.append(0x55)
            
            # 打印发送的指令到日志
            hex_data = ' '.join([f'{b:02X}' for b in protocol_data])
            print(f"📤 发送指令: {hex_data}")
            
            # 通知GUI发送了指令（包含hex数据）
            if self.response_callback:
                self.response_callback(client_id, command_id, command_type, data, hex_sent=hex_data)
            
            # 发送数据
            self.clients[client_id].send(bytes(protocol_data))
            return True
            
        except Exception as e:
            print(f"发送指令失败: {e}")
            return False
    
    def send_coin(self, client_id: str, coin_amount: int = 1) -> bool:
        """发送投币指令（指令ID：02）"""
        # 根据协议文档：8A 04 02 01 投币方波个数 校验和 55
        # 限制投币数量在1-255之间
        coin_amount = max(1, min(255, coin_amount))
        return self.send_command(client_id, 0x02, 0x01, [coin_amount])
    
    def send_joystick(self, client_id: str, direction: str) -> bool:
        """发送摇杆指令"""
        direction_map = {
            "上": 1,
            "下": 2,
            "左": 3,
            "右": 4,
            "松开": 0
        }
        direction_code = direction_map.get(direction, 0)
        return self.send_command(client_id, 0x03, 0x01, [direction_code])
    
    def send_long_press_button(self, client_id: str, button_name: str) -> bool:
        """发送长按按钮指令（指令ID：08）"""
        # 长按按键指令 - 4字节数据表示25个按键
        if button_name in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']:
            # 第一个字节对应A-H
            key_index = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'].index(button_name)
            data = [1 << key_index, 0, 0, 0]
            return self.send_command(client_id, 0x08, 0x01, data)
        elif button_name in ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听']:
            # 第二个字节对应I-N、胡、听
            key_index = ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听'].index(button_name)
            data = [0, 1 << key_index, 0, 0]
            return self.send_command(client_id, 0x08, 0x01, data)
        elif button_name in ['吃', '碰', '杠', '得分', '小', '倍', '大', '押']:
            # 第三个字节对应吃、碰、杠、得分、小、倍、大、押
            key_index = ['吃', '碰', '杠', '得分', '小', '倍', '大', '押'].index(button_name)
            data = [0, 0, 1 << key_index, 0]
            return self.send_command(client_id, 0x08, 0x01, data)
        elif button_name == '开始':
            # 第四个字节对应开始
            data = [0, 0, 0, 1]
            return self.send_command(client_id, 0x08, 0x01, data)
        
        return False
    
    def send_click_button(self, client_id: str, button_name: str) -> bool:
        """发送单击按钮指令（指令ID：09）"""
        # 单击按键指令 - 4字节数据表示25个按键
        if button_name in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']:
            # 第一个字节对应A-H
            key_index = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H'].index(button_name)
            data = [1 << key_index, 0, 0, 0]
            return self.send_command(client_id, 0x09, 0x01, data)
        elif button_name in ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听']:
            # 第二个字节对应I-N、胡、听
            key_index = ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听'].index(button_name)
            data = [0, 1 << key_index, 0, 0]
            return self.send_command(client_id, 0x09, 0x01, data)
        elif button_name in ['吃', '碰', '杠', '得分', '小', '倍', '大', '押']:
            # 第三个字节对应吃、碰、杠、得分、小、倍、大、押
            key_index = ['吃', '碰', '杠', '得分', '小', '倍', '大', '押'].index(button_name)
            data = [0, 0, 1 << key_index, 0]
            return self.send_command(client_id, 0x09, 0x01, data)
        elif button_name == '开始':
            # 第四个字节对应开始
            data = [0, 0, 0, 1]
            return self.send_command(client_id, 0x09, 0x01, data)
        
        return False
    
    def send_key_release(self, client_id: str, button_name: str) -> bool:
        """发送按键松开指令（指令ID：08，数据全为00表示松开）"""
        # 按键松开指令 - 4字节数据全为00表示所有按键松开
        data = [0x00, 0x00, 0x00, 0x00]
        return self.send_command(client_id, 0x08, 0x01, data)
    
    def get_connected_clients(self) -> List[str]:
        """获取已连接的客户端列表"""
        client_list = list(self.clients.keys())
        # 只在客户端数量变化时输出调试信息
        if not hasattr(self, '_last_client_count') or len(client_list) != self._last_client_count:
            print(f"DEBUG: 客户端数量变化 - 当前连接: {client_list}")
            self._last_client_count = len(client_list)
        return client_list
    
    def is_server_running(self) -> bool:
        """检查服务器是否正在运行"""
        return self.server_running 