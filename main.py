import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import socket
import subprocess
import platform
import queue
from game_controller import GameController

class GameControlGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("游戏控制器 - TCP服务器")
        self.root.geometry("1200x800")
        
        # 创建消息队列用于线程安全的UI更新
        self.message_queue = queue.Queue()
        
        # 性能优化：减少UI更新频率
        self.last_ui_update = 0
        self.ui_update_interval = 0.1  # 100ms更新间隔
        
        # 防重复点击状态跟踪
        self.button_states = {}  # 跟踪每个按钮的状态
        
        # 创建游戏控制器，传入回调函数
        self.controller = GameController(response_callback=self.on_response_received)
        
        # 投币计数
        self.coin_count = 0
        
        # 退币状态管理
        self.return_coin_state = {
            'active': False,          # 是否正在退币流程中
            'timer': None,           # 定时器引用
            'retry_count': 0,        # 重试次数
            'max_retries': 10        # 最大重试次数
        }
        
        # 创建界面
        self.create_widgets()
        
        # 启动消息处理
        self.process_messages()
        
        # 启动客户端列表更新线程（降低频率）
        self.update_client_list()
    
    def create_widgets(self):
        # 创建主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置网格权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # 服务器控制区域
        self.create_server_control(main_frame)
        
        # 客户端列表区域
        self.create_client_list(main_frame)
        
        # 控制按钮区域
        self.create_control_buttons(main_frame)
        
        # 日志区域
        self.create_log_area(main_frame)
    
    def create_server_control(self, parent):
        """创建服务器控制区域"""
        server_frame = ttk.LabelFrame(parent, text="服务器控制", padding="5")
        server_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 网络接口选择
        ttk.Label(server_frame, text="网络接口:").grid(row=0, column=0, padx=(0, 5))
        self.interface_var = tk.StringVar(value="0.0.0.0 (所有接口)")
        self.interface_combo = ttk.Combobox(server_frame, textvariable=self.interface_var, width=20, state="readonly")
        self.interface_combo.grid(row=0, column=1, padx=(0, 10))
        
        # 获取网络接口列表
        self.update_interface_list()
        
        # 服务器地址和端口
        ttk.Label(server_frame, text="地址:").grid(row=0, column=2, padx=(0, 5))
        self.host_var = tk.StringVar(value="0.0.0.0")
        self.host_entry = ttk.Entry(server_frame, textvariable=self.host_var, width=15)
        self.host_entry.grid(row=0, column=3, padx=(0, 10))
        
        ttk.Label(server_frame, text="端口:").grid(row=0, column=4, padx=(0, 5))
        self.port_var = tk.StringVar(value="8888")
        self.port_entry = ttk.Entry(server_frame, textvariable=self.port_var, width=10)
        self.port_entry.grid(row=0, column=5, padx=(0, 10))
        
        # 启动/停止按钮
        self.start_button = ttk.Button(server_frame, text="启动服务器", command=self.start_server)
        self.start_button.grid(row=0, column=6, padx=(0, 5))
        
        self.stop_button = ttk.Button(server_frame, text="停止服务器", command=self.stop_server, state="disabled")
        self.stop_button.grid(row=0, column=7)
        
        # 服务器状态
        self.status_var = tk.StringVar(value="服务器未启动")
        ttk.Label(server_frame, textvariable=self.status_var).grid(row=0, column=8, padx=(20, 0))
        
        # 绑定接口选择事件
        self.interface_combo.bind('<<ComboboxSelected>>', self.on_interface_selected)
    
    def create_client_list(self, parent):
        """创建客户端列表区域"""
        client_frame = ttk.LabelFrame(parent, text="已连接客户端", padding="5")
        client_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 客户端选择下拉框
        ttk.Label(client_frame, text="选择客户端:").grid(row=0, column=0, padx=(0, 5))
        self.client_var = tk.StringVar()
        self.client_combo = ttk.Combobox(client_frame, textvariable=self.client_var, width=30, state="readonly")
        self.client_combo.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # 按钮框架
        button_frame = ttk.Frame(client_frame)
        button_frame.grid(row=0, column=2, padx=(0, 10))
        
        ttk.Button(button_frame, text="刷新", command=self.refresh_client_list).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(button_frame, text="测试连接", command=self.test_client_connection).grid(row=0, column=1)
        
        # 连接状态显示
        self.connection_status_var = tk.StringVar(value="未连接")
        ttk.Label(client_frame, textvariable=self.connection_status_var).grid(row=0, column=3, padx=(10, 0))
        
        # 绑定客户端选择变化事件
        self.client_combo.bind('<<ComboboxSelected>>', self.on_client_selected)
        
        # 配置网格权重
        client_frame.columnconfigure(1, weight=1)
    
    def create_control_buttons(self, parent):
        """创建控制按钮区域"""
        control_frame = ttk.LabelFrame(parent, text="游戏控制", padding="5")
        control_frame.grid(row=2, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 10))
        
        # 投币控制
        coin_frame = ttk.LabelFrame(control_frame, text="投币控制", padding=10)
        coin_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 第一行：投币数量输入
        ttk.Label(coin_frame, text="投币数量:").grid(row=0, column=0, padx=(0, 5))
        self.coin_amount_var = tk.StringVar(value="1")
        self.coin_amount_entry = ttk.Entry(coin_frame, textvariable=self.coin_amount_var, width=8)
        self.coin_amount_entry.grid(row=0, column=1, padx=(0, 10))
        
        # 绑定输入验证和回车事件
        vcmd = (self.root.register(self.validate_coin_input), '%P')
        self.coin_amount_entry.config(validate='key', validatecommand=vcmd)
        self.coin_amount_entry.bind('<Return>', lambda e: self.send_coin())
        
        self.coin_button = ttk.Button(coin_frame, text="投币", command=self.send_coin)
        self.coin_button.grid(row=0, column=2, padx=5)
        self.return_coin_button = ttk.Button(coin_frame, text="退币", command=self.return_coins)
        self.return_coin_button.grid(row=0, column=3, padx=5)
        
        # 停止退币按钮（初始隐藏）
        self.stop_return_button = ttk.Button(coin_frame, text="停止退币", command=self.manual_stop_return_coin)
        
        # 退币状态显示
        self.return_coin_status_var = tk.StringVar(value="")
        self.return_coin_status_label = ttk.Label(coin_frame, textvariable=self.return_coin_status_var, foreground="blue")
        self.return_coin_status_label.grid(row=0, column=4, padx=(10, 0))
        
        # 第二行：累计投币统计
        ttk.Label(coin_frame, text="累计投币:").grid(row=1, column=0, padx=(0, 5), pady=(10, 0))
        self.coin_count_var = tk.StringVar(value="0")
        ttk.Label(coin_frame, textvariable=self.coin_count_var).grid(row=1, column=1, pady=(10, 0))
        
        # 快捷投币按钮
        ttk.Button(coin_frame, text="投1币", command=lambda: self.quick_coin(1)).grid(row=1, column=2, padx=2, pady=(10, 0))
        ttk.Button(coin_frame, text="投5币", command=lambda: self.quick_coin(5)).grid(row=1, column=3, padx=2, pady=(10, 0))
        ttk.Button(coin_frame, text="投10币", command=lambda: self.quick_coin(10)).grid(row=1, column=4, padx=2, pady=(10, 0))
        
        # 摇杆控制
        joystick_frame = ttk.LabelFrame(control_frame, text="摇杆控制", padding=10)
        joystick_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.up_button = ttk.Button(joystick_frame, text="上", command=lambda: self.send_joystick("上"))
        self.up_button.grid(row=0, column=1, padx=2)
        
        self.left_button = ttk.Button(joystick_frame, text="左", command=lambda: self.send_joystick("左"))
        self.left_button.grid(row=1, column=0, padx=2)
        
        self.down_button = ttk.Button(joystick_frame, text="下", command=lambda: self.send_joystick("下"))
        self.down_button.grid(row=1, column=1, padx=2)
        
        self.right_button = ttk.Button(joystick_frame, text="右", command=lambda: self.send_joystick("右"))
        self.right_button.grid(row=1, column=2, padx=2)
        
        # A-H按键控制（智能按键：短按/长按/松开）
        ah_frame = ttk.LabelFrame(control_frame, text="A-H智能按键（短按<1秒 / 长按≥1秒 / 松开）", padding=10)
        ah_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.ah_buttons = []
        self.ah_button_timers = {}  # 存储每个按钮的定时器
        self.ah_button_states = {}  # 存储每个按钮的状态
        
        for i, key in enumerate(['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']):
            btn = ttk.Button(ah_frame, text=key)
            # 绑定按下和松开事件
            btn.bind('<Button-1>', lambda e, k=key: self.on_ah_button_press(k))
            btn.bind('<ButtonRelease-1>', lambda e, k=key: self.on_ah_button_release(k))
            btn.grid(row=0, column=i, padx=2)
            self.ah_buttons.append(btn)
            # 初始化按钮状态
            self.ah_button_states[key] = {'pressed': False, 'long_pressed': False}
        
        # I-N、胡、听按键控制（长按）
        other1_frame = ttk.LabelFrame(control_frame, text="I-N、胡、听按键控制（长按）", padding=10)
        other1_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.other1_buttons = []
        for i, key in enumerate(['I', 'J', 'K', 'L', 'M', 'N', '胡', '听']):
            btn = ttk.Button(other1_frame, text=key, command=lambda k=key: self.send_long_press_button(k))
            btn.grid(row=0, column=i, padx=2)
            self.other1_buttons.append(btn)
        
        # 吃、碰、杠、得分、小、倍、大、押按键控制（长按）
        other2_frame = ttk.LabelFrame(control_frame, text="吃、碰、杠、得分、小、倍、大、押按键控制（长按）", padding=10)
        other2_frame.grid(row=4, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.other2_buttons = []
        for i, key in enumerate(['吃', '碰', '杠', '得分', '小', '倍', '大', '押']):
            btn = ttk.Button(other2_frame, text=key, command=lambda k=key: self.send_long_press_button(k))
            btn.grid(row=0, column=i, padx=2)
            self.other2_buttons.append(btn)
        
        # 开始按键控制（长按）
        start_frame = ttk.LabelFrame(control_frame, text="开始按键控制（长按）", padding=10)
        start_frame.grid(row=5, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.start_game_button = ttk.Button(start_frame, text="开始", command=lambda: self.send_long_press_button('开始'))
        self.start_game_button.grid(row=0, column=0, padx=2)
        

        
        # 其他功能按钮
        function_frame = ttk.LabelFrame(control_frame, text="功能控制", padding="5")
        function_frame.grid(row=6, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(function_frame, text="查询礼品", command=self.query_gift).grid(row=0, column=0, padx=5)
        ttk.Button(function_frame, text="套牛模式开始", command=self.cow_mode_start).grid(row=0, column=1, padx=5)
        ttk.Button(function_frame, text="套牛故障清除", command=self.cow_mode_clear).grid(row=0, column=2, padx=5)
        ttk.Button(function_frame, text="套牛请求礼品", command=self.cow_request_gift).grid(row=0, column=3, padx=5)
        ttk.Button(function_frame, text="清零", command=self.clear_settlement).grid(row=0, column=4, padx=5)
        ttk.Button(function_frame, text="退彩票", command=self.return_ticket).grid(row=0, column=5, padx=5)
        
        # 配置网格权重
        control_frame.columnconfigure(0, weight=1)
    
    def create_log_area(self, parent):
        """创建日志区域"""
        log_frame = ttk.LabelFrame(parent, text="日志", padding="5")
        log_frame.grid(row=2, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 日志过滤控制
        filter_frame = ttk.Frame(log_frame)
        filter_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
        
        ttk.Label(filter_frame, text="显示:").grid(row=0, column=0, padx=(0, 5))
        
        # 日志类型过滤
        self.show_commands = tk.BooleanVar(value=True)
        self.show_responses = tk.BooleanVar(value=True)
        self.show_connections = tk.BooleanVar(value=True)
        self.show_info = tk.BooleanVar(value=True)
        self.show_hex = tk.BooleanVar(value=True)
        
        ttk.Checkbutton(filter_frame, text="指令", variable=self.show_commands).grid(row=0, column=1, padx=2)
        ttk.Checkbutton(filter_frame, text="回复", variable=self.show_responses).grid(row=0, column=2, padx=2)
        ttk.Checkbutton(filter_frame, text="连接", variable=self.show_connections).grid(row=0, column=3, padx=2)
        ttk.Checkbutton(filter_frame, text="信息", variable=self.show_info).grid(row=0, column=4, padx=2)
        ttk.Checkbutton(filter_frame, text="十六进制", variable=self.show_hex).grid(row=0, column=5, padx=2)
        
        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(log_frame, width=50, height=20)
        self.log_text.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 按钮框架
        button_frame = ttk.Frame(log_frame)
        button_frame.grid(row=2, column=0, pady=(5, 0))
        
        ttk.Button(button_frame, text="清除日志", command=self.clear_log).grid(row=0, column=0, padx=(0, 5))
        ttk.Button(button_frame, text="导出日志", command=self.export_log).grid(row=0, column=1, padx=(0, 5))
        ttk.Button(button_frame, text="自动滚动", command=self.toggle_auto_scroll).grid(row=0, column=2)
        
        # 自动滚动状态
        self.auto_scroll = True
        
        # 配置网格权重
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(1, weight=1)
    
    def log(self, message, log_type="info"):
        """添加日志信息"""
        if not self.should_show_log(log_type):
            return
            
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        # 限制日志长度，避免内存占用过大
        current_text = self.log_text.get(1.0, tk.END)
        if len(current_text) > 50000:  # 如果日志超过50KB，清除旧内容
            self.log_text.delete(1.0, "2.0")  # 删除第一行
        
        self.log_text.insert(tk.END, log_entry)
        
        # 自动滚动
        if self.auto_scroll:
            self.log_text.see(tk.END)
        
        # 限制日志显示行数，提高性能
        lines = self.log_text.get(1.0, tk.END).split('\n')
        if len(lines) > 1000:  # 如果超过1000行，删除前500行
            self.log_text.delete(1.0, "501.0")
    
    def log_command(self, client_id, command_id, command_type, data=None):
        """记录发送的指令"""
        command_names = {
            0x01: "获取下位机ID",
            0x02: "投币命令",
            0x03: "摇杆指令",
            0x05: "查询礼品输入",
            0x06: "套牛模式开始",
            0x07: "套牛模式故障清除",
            0x08: "按键指令",
            0x09: "单击按键指令",
            0x0A: "结算指令",
            0x0B: "套牛模式请求礼品"
        }
        
        command_name = command_names.get(command_id, f"未知指令({command_id:02X})")
        data_str = ""
        if data:
            data_str = f" 数据: {[f'{x:02X}' for x in data]}"
        
        self.log(f"📤 发送指令到 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "command")
    
    def log_command_with_hex(self, client_id, command_id, command_type, data, hex_data):
        """记录发送的指令（包含十六进制数据）"""
        command_names = {
            0x01: "获取下位机ID",
            0x02: "投币命令",
            0x03: "摇杆指令",
            0x05: "查询礼品输入",
            0x06: "套牛模式开始",
            0x07: "套牛模式故障清除",
            0x08: "按键指令",
            0x09: "单击按键指令",
            0x0A: "结算指令",
            0x0B: "套牛模式请求礼品"
        }
        
        command_name = command_names.get(command_id, f"未知指令({command_id:02X})")
        data_str = ""
        if data:
            data_str = f" 数据: {[f'{x:02X}' for x in data]}"
        
        self.log(f"📤 发送指令到 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "command")
        if self.show_hex.get():
            self.log(f"   十六进制: {hex_data}", "command")
    
    def log_response(self, client_id, command_id, command_type, data=None):
        """记录收到的回复"""
        command_names = {
            0x01: "获取下位机ID",
            0x02: "投币命令",
            0x03: "摇杆指令",
            0x05: "查询礼品输入",
            0x06: "套牛模式开始",
            0x07: "套牛模式故障清除",
            0x08: "按键指令",
            0x09: "单击按键指令",
            0x0A: "结算指令",
            0x0B: "套牛模式请求礼品"
        }
        
        command_name = command_names.get(command_id, f"未知指令({command_id:02X})")
        data_str = ""
        if data:
            data_str = f" 数据: {[f'{x:02X}' for x in data]}"
        
        # 根据command_type区分显示
        if command_type == 0x01:
            # 这是来自下位机的指令请求
            self.log(f"📤 收到指令从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
        elif command_type == 0x02:
            # 这是下位机对我们指令的响应确认
            self.log(f"✅ 收到响应确认从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
        else:
            # 其他类型
            self.log(f"📥 收到数据从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
    
    def log_response_with_hex(self, client_id, command_id, command_type, data, hex_data):
        """记录收到的回复（包含十六进制数据）"""
        command_names = {
            0x01: "获取下位机ID",
            0x02: "投币命令",
            0x03: "摇杆指令",
            0x05: "查询礼品输入",
            0x06: "套牛模式开始",
            0x07: "套牛模式故障清除",
            0x08: "按键指令",
            0x09: "单击按键指令",
            0x0A: "结算指令",
            0x0B: "套牛模式请求礼品"
        }
        
        command_name = command_names.get(command_id, f"未知指令({command_id:02X})")
        data_str = ""
        if data:
            data_str = f" 数据: {[f'{x:02X}' for x in data]}"
        
        # 根据command_type区分显示
        if command_type == 0x01:
            # 这是来自下位机的指令请求
            self.log(f"📤 收到指令从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
        elif command_type == 0x02:
            # 这是下位机对我们指令的响应确认
            self.log(f"✅ 收到响应确认从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
        else:
            # 其他类型
            self.log(f"📥 收到数据从 {client_id}: {command_name} (ID:{command_id:02X}, 类型:{command_type:02X}){data_str}", "response")
        
        if self.show_hex.get():
            self.log(f"   十六进制: {hex_data}", "response")
    
    def log_connection(self, client_id, connected=True):
        """记录连接状态"""
        if connected:
            self.log(f"🔗 客户端 {client_id} 已连接", "connection")
        else:
            self.log(f"❌ 客户端 {client_id} 已断开连接", "connection")
    
    def clear_log(self):
        """清除日志"""
        self.log_text.delete(1.0, tk.END)
    
    def export_log(self):
        """导出日志到文件"""
        try:
            from tkinter import filedialog
            filename = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
                title="导出日志"
            )
            if filename:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.get(1.0, tk.END))
                messagebox.showinfo("成功", f"日志已导出到: {filename}")
        except Exception as e:
            messagebox.showerror("错误", f"导出日志失败: {e}")
    
    def toggle_auto_scroll(self):
        """切换自动滚动"""
        self.auto_scroll = not self.auto_scroll
        if self.auto_scroll:
            self.log_text.see(tk.END)
    
    def should_show_log(self, log_type):
        """检查是否应该显示特定类型的日志"""
        if log_type == "command" and not self.show_commands.get():
            return False
        elif log_type == "response" and not self.show_responses.get():
            return False
        elif log_type == "connection" and not self.show_connections.get():
            return False
        elif log_type == "info" and not self.show_info.get():
            return False
        elif log_type == "hex" and not self.show_hex.get():
            return False
        return True
    
    def start_server(self):
        """启动服务器"""
        try:
            # 获取主机地址和端口号
            host = self.host_var.get()
            port = int(self.port_var.get())
            
            # 启动服务器
            success = self.controller.start_server(host, port)
            
            if success:
                self.add_log_message(f"服务器启动成功，监听地址: {host}:{port}", "success")
                # 使用消息队列更新状态
                self.message_queue.put({
                    'type': 'update_status',
                    'data': {
                        'status': f"服务器运行中 ({host}:{port})",
                        'start_button': 'disabled',
                        'stop_button': 'normal'
                    }
                })
            else:
                self.add_log_message("服务器启动失败", "error")
                
        except ValueError:
            messagebox.showerror("错误", "端口号必须是数字")
        except Exception as e:
            self.add_log_message(f"启动服务器时出错: {e}", "error")
    
    def is_port_in_use(self, port):
        """检查端口是否被占用"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(('localhost', port))
                return False
        except OSError:
            return True
    
    def show_network_info(self, host, port):
        """显示网络连接信息"""
        if host == "0.0.0.0":
            # 获取本机IP地址
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
                
                info = f"""
服务器启动成功！

本地访问: localhost:{port}
局域网访问: {local_ip}:{port}

请确保：
1. 防火墙允许端口 {port} 的TCP连接
2. 局域网设备与服务器在同一网络
3. 路由器未阻止该端口

客户端连接地址: {local_ip}:{port}
"""
            except:
                info = f"""
服务器启动成功！

本地访问: localhost:{port}
局域网访问: 请检查网络配置

请确保防火墙允许端口 {port} 的TCP连接
"""
        else:
            info = f"""
服务器启动成功！

绑定地址: {host}:{port}

请确保：
1. 防火墙允许端口 {port} 的TCP连接
2. 局域网设备与服务器在同一网络

客户端连接地址: {host}:{port}
"""
        
        self.log(info)
        messagebox.showinfo("服务器信息", info)
    
    def stop_server(self):
        """停止服务器"""
        try:
            self.controller.stop_server()
            self.add_log_message("服务器已停止", "info")
            
            # 使用消息队列更新状态
            self.message_queue.put({
                'type': 'update_status',
                'data': {
                    'status': "服务器已停止",
                    'start_button': 'normal',
                    'stop_button': 'disabled'
                }
            })
            
        except Exception as e:
            self.add_log_message(f"停止服务器时出错: {e}", "error")
    
    def refresh_client_list(self):
        """手动刷新客户端列表"""
        try:
            print("DEBUG: 手动刷新客户端列表")
            clients = self.controller.get_connected_clients()
            print(f"DEBUG: 手动刷新获取到的客户端: {clients}")
            
            # 直接更新UI
            self._update_client_list_ui(clients)
            
            # 显示刷新结果
            if clients:
                self.add_log_message(f"刷新完成，发现 {len(clients)} 个客户端", "info")
            else:
                self.add_log_message("刷新完成，没有连接的客户端", "info")
                
        except Exception as e:
            print(f"手动刷新客户端列表时出错: {e}")
            self.add_log_message(f"刷新客户端列表失败: {e}", "error")
    
    def update_client_list(self):
        """更新客户端列表（降低频率）"""
        try:
            clients = self.controller.get_connected_clients()
            # 直接使用返回的字符串列表，不要再格式化！
            print(f"DEBUG: 当前连接的客户端: {clients}")  # 调试信息
            
            # 使用消息队列进行线程安全的UI更新
            self.message_queue.put({
                'type': 'update_clients',
                'data': clients  # 直接传递字符串列表
            })
            
        except Exception as e:
            print(f"更新客户端列表时出错: {e}")
        
        # 降低更新频率到5秒一次，减少界面卡顿
        self.root.after(5000, self.update_client_list)
    
    def get_selected_client(self):
        """获取选中的客户端"""
        selected_client = self.client_var.get()
        print(f"DEBUG: 当前选中的客户端: '{selected_client}'")  # 调试信息
        
        # 验证选中的客户端是否有效
        if selected_client and selected_client.strip():
            # 检查客户端是否仍然连接
            connected_clients = self.controller.get_connected_clients()
            if selected_client in connected_clients:
                return selected_client
            else:
                print(f"DEBUG: 选中的客户端 '{selected_client}' 已断开连接")
                # 如果选中的客户端已断开，尝试选择第一个可用的
                if connected_clients:
                    first_client = connected_clients[0]
                    self.client_var.set(first_client)
                    print(f"DEBUG: 自动切换到第一个客户端: {first_client}")
                    return first_client
                else:
                    self.client_var.set("")
                    return None
        
        return None
    
    def send_coin(self):
        """发送投币指令"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        # 获取投币数量
        try:
            coin_amount = int(self.coin_amount_var.get())
            if coin_amount <= 0:
                messagebox.showwarning("警告", "投币数量必须大于0")
                return
            if coin_amount > 255:
                messagebox.showwarning("警告", "投币数量不能超过255")
                return
        except ValueError:
            messagebox.showwarning("警告", "请输入有效的投币数量")
            return
            
        # 防重复点击
        self.coin_button.config(state="disabled")
        
        try:
            success = self.controller.send_coin(client, coin_amount)
            if success:
                self.coin_count += coin_amount
                self.coin_count_var.set(str(self.coin_count))
                self.add_log_message(f"向 {client} 发送投币指令成功，数量: {coin_amount}", "success")
            else:
                self.add_log_message(f"向 {client} 发送投币指令失败", "error")
        except Exception as e:
            self.add_log_message(f"发送投币指令时出错: {e}", "error")
        finally:
            # 1秒后重新启用按钮
            self.root.after(1000, lambda: self.coin_button.config(state="normal"))
    
    def quick_coin(self, amount):
        """快捷投币"""
        self.coin_amount_var.set(str(amount))
        self.send_coin()
    
    def validate_coin_input(self, value):
        """验证投币数量输入"""
        if value == "":
            return True  # 允许空值
        try:
            num = int(value)
            return 1 <= num <= 255  # 只允许1-255的数字
        except ValueError:
            return False  # 不允许非数字
    
    def return_coins(self):
        """退币"""
        if self.return_coin_state['active']:
            messagebox.showwarning("警告", "退币流程正在进行中，请等待完成")
            return
            
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
            
        if self.coin_count <= 0:
            messagebox.showinfo("提示", "没有可退的币")
            return
            
        # 开始退币流程
        self.start_return_coin_process(client)
    
    def start_return_coin_process(self, client):
        """开始退币流程"""
        self.add_log_message("开始退币流程...", "info")
        
        # 设置退币状态
        self.return_coin_state['active'] = True
        self.return_coin_state['retry_count'] = 0
        
        # 更新界面状态
        self.return_coin_button.grid_remove()  # 隐藏退币按钮
        self.stop_return_button.grid(row=0, column=3, padx=5)  # 显示停止按钮
        self.return_coin_status_var.set("正在退币...")
        
        # 第一步：发送清零指令
        self.send_clear_for_return_coin(client)
    
    def send_clear_for_return_coin(self, client):
        """发送清零指令（退币流程第一步）"""
        self.add_log_message("退币流程：发送清零指令", "info")
        self.return_coin_status_var.set("发送清零指令...")
        
        if self.controller.send_command(client, 0x0A, 0x01, [0xFF]):
            # 清零指令发送成功，等待500ms后发送第一次退彩票指令
            self.root.after(500, lambda: self.send_return_ticket_for_coin(client))
        else:
            self.add_log_message("发送清零指令失败", "error")
            self.stop_return_coin_process()
    
    def send_return_ticket_for_coin(self, client):
        """发送退彩票指令（退币流程）"""
        if not self.return_coin_state['active']:
            return
            
        self.add_log_message("退币流程：发送退彩票指令", "info")
        self.return_coin_status_var.set(f"发送退彩票指令... (重试:{self.return_coin_state['retry_count']})")
        
        if self.controller.send_command(client, 0x0A, 0x01, [0xFE]):
            # 退彩票指令发送成功，设置1秒后重复发送的定时器
            timer = self.root.after(1000, lambda: self.send_return_ticket_for_coin(client))
            self.return_coin_state['timer'] = timer
        else:
            self.add_log_message("发送退彩票指令失败", "error")
            self.stop_return_coin_process()
    
    def process_return_coin_response(self, client_id, data):
        """处理退币响应数据"""
        if not self.return_coin_state['active']:
            return
            
        try:
            # 解析响应数据：结算指令 (ID:0A, 类型:03) 数据: ['00', '00', '00', '6E']
            # data 是4个字节的数组，最后一个字节是退币数量
            hex_data = ' '.join([f'{b:02X}' for b in data]) if isinstance(data, (list, bytes)) else str(data)
            self.add_log_message(f"退币响应数据: {hex_data}", "info")
            
            if len(data) >= 4:
                # 检查是否全为0（表示无退币）
                if all(b == 0 for b in data):
                    # 全为0，继续监听
                    self.add_log_message(f"退币响应：无退币（00 00 00 00），继续监听... (第{self.return_coin_state['retry_count'] + 1}次)", "info")
                    
                    # 检查是否需要重试
                    self.return_coin_state['retry_count'] += 1
                    if self.return_coin_state['retry_count'] >= self.return_coin_state['max_retries']:
                        self.add_log_message("退币重试次数过多，重新开始流程", "info")
                        # 通过消息队列安全地重新开始流程
                        self.message_queue.put({
                            'type': 'restart_return_coin',
                            'data': {'client_id': client_id}
                        })
                else:
                    # 不全为0，表示有退币，最后一个字节是退币数量
                    coin_count = data[3]  # 第4个字节（索引3）是退币数量
                    self.add_log_message(f"解析退币数量: {coin_count} (0x{coin_count:02X})", "info")
                    
                    if coin_count > 0:
                        # 退币成功 - 使用消息队列安全更新UI
                        self.add_log_message(f"退币成功！退回 {coin_count} 个币", "success")
                        
                        # 通过消息队列安全地处理退币成功
                        self.message_queue.put({
                            'type': 'return_coin_success',
                            'data': {
                                'coin_count': coin_count,
                                'original_count': self.coin_count
                            }
                        })
                    else:
                        # 虽然不全为0但退币数量为0，继续监听
                        self.add_log_message("退币响应：数据不为空但退币数量为0，继续监听...", "info")
            else:
                self.add_log_message(f"退币响应数据长度不足: {len(data)}字节", "error")
                    
        except Exception as e:
            self.add_log_message(f"解析退币响应数据时出错: {e}", "error")
    
    def restart_return_coin_process(self, client):
        """重新开始退币流程"""
        self.add_log_message("重新开始退币流程", "info")
        self.return_coin_status_var.set("重新开始流程...")
        
        # 停止当前定时器
        if self.return_coin_state['timer']:
            self.root.after_cancel(self.return_coin_state['timer'])
            self.return_coin_state['timer'] = None
        
        # 重置重试计数
        self.return_coin_state['retry_count'] = 0
        
        # 重新发送清零指令
        self.send_clear_for_return_coin(client)
    
    def stop_return_coin_process(self):
        """停止退币流程"""
        self.add_log_message("退币流程结束", "info")
        
        # 停止定时器
        if self.return_coin_state['timer']:
            self.root.after_cancel(self.return_coin_state['timer'])
            self.return_coin_state['timer'] = None
        
        # 重置状态
        self.return_coin_state['active'] = False
        self.return_coin_state['retry_count'] = 0
        
        # 恢复界面状态
        self.stop_return_button.grid_remove()  # 隐藏停止按钮
        self.return_coin_button.grid(row=0, column=3, padx=5)  # 显示退币按钮
        self.return_coin_status_var.set("")
    
    def manual_stop_return_coin(self):
        """手动停止退币流程"""
        if self.return_coin_state['active']:
            self.add_log_message("用户手动停止退币流程", "info")
            self.stop_return_coin_process()
            # 使用root.after确保在主线程中显示弹窗
            self.root.after(100, lambda: messagebox.showinfo("提示", "退币流程已停止"))
        else:
            # 使用root.after确保在主线程中显示弹窗
            self.root.after(100, lambda: messagebox.showinfo("提示", "当前没有进行中的退币流程"))
    
    def send_joystick(self, direction):
        """发送摇杆指令"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
            
        # 防重复点击
        button = getattr(self, f"{direction}_button", None)
        if button:
            button.config(state="disabled")
        
        try:
            success = self.controller.send_joystick(client, direction)
            if success:
                self.add_log_message(f"向 {client} 发送摇杆指令: {direction}", "success")
            else:
                self.add_log_message(f"向 {client} 发送摇杆指令失败: {direction}", "error")
        except Exception as e:
            self.add_log_message(f"发送摇杆指令时出错: {e}", "error")
        finally:
            # 0.5秒后重新启用按钮
            if button:
                self.root.after(500, lambda: button.config(state="normal"))
    
    def on_ah_button_press(self, button_name):
        """A-H按键按下事件"""
        print(f"DEBUG: 按钮 {button_name} 被按下")
        
        # 检查按钮是否已经被按下（防止重复触发）
        if self.ah_button_states[button_name]['pressed']:
            return
        
        # 设置按钮状态为已按下
        self.ah_button_states[button_name]['pressed'] = True
        self.ah_button_states[button_name]['long_pressed'] = False
        
        # 立即发送单击指令
        client = self.get_selected_client()
        if client:
            success = self.controller.send_click_button(client, button_name)
            if success:
                self.add_log_message(f"向 {client} 发送单击指令: {button_name}", "success")
            else:
                self.add_log_message(f"向 {client} 发送单击指令失败: {button_name}", "error")
        
        # 设置1秒定时器，如果超过1秒则发送长按指令
        def send_long_press():
            if self.ah_button_states[button_name]['pressed'] and not self.ah_button_states[button_name]['long_pressed']:
                # 仍然处于按下状态且未发送过长按指令
                self.ah_button_states[button_name]['long_pressed'] = True
                if client:
                    success = self.controller.send_long_press_button(client, button_name)
                    if success:
                        self.add_log_message(f"向 {client} 发送长按指令: {button_name}", "success")
                    else:
                        self.add_log_message(f"向 {client} 发送长按指令失败: {button_name}", "error")
        
        # 保存定时器引用，以便在松开时取消
        timer = self.root.after(1000, send_long_press)  # 1000ms = 1秒
        self.ah_button_timers[button_name] = timer
    
    def on_ah_button_release(self, button_name):
        """A-H按键松开事件"""
        print(f"DEBUG: 按钮 {button_name} 被松开")
        
        # 检查按钮是否确实处于按下状态
        if not self.ah_button_states[button_name]['pressed']:
            return
        
        # 取消长按定时器（如果还在等待中）
        if button_name in self.ah_button_timers:
            self.root.after_cancel(self.ah_button_timers[button_name])
            del self.ah_button_timers[button_name]
        
        # 发送按键松开指令
        client = self.get_selected_client()
        if client:
            success = self.controller.send_key_release(client, button_name)
            if success:
                self.add_log_message(f"向 {client} 发送按键松开指令: {button_name} (数据:00 00 00 00)", "success")
            else:
                self.add_log_message(f"向 {client} 发送按键松开指令失败: {button_name}", "error")
        
        # 重置按钮状态
        self.ah_button_states[button_name]['pressed'] = False
        self.ah_button_states[button_name]['long_pressed'] = False
    
    def send_long_press_button(self, button_name):
        """发送长按指令（用于其他按键）"""
        # 创建唯一的按钮标识符
        button_key = f"long_press_{button_name}"
        
        # 检查按钮是否正在处理中
        if self.button_states.get(button_key, False):
            print(f"DEBUG: 按钮 {button_name} 正在处理中，忽略重复点击")
            return
        
        # 设置按钮为处理中状态
        self.button_states[button_key] = True
        
        # 找到对应的按钮并禁用
        button_to_disable = self._find_button_object(button_name, "long_press")
        if button_to_disable:
            button_to_disable.config(state="disabled")
        
        try:
            client = self.get_selected_client()
            if not client:
                messagebox.showwarning("警告", "请先选择客户端")
                return
            
            # 发送长按指令
            success = self.controller.send_long_press_button(client, button_name)
            if success:
                self.add_log_message(f"向 {client} 发送长按指令: {button_name}", "success")
            else:
                self.add_log_message(f"向 {client} 发送长按指令失败: {button_name}", "error")
        except Exception as e:
            self.add_log_message(f"发送长按指令时出错: {e}", "error")
        finally:
            # 0.5秒后重新启用按钮并清除状态
            def reset_button():
                if button_to_disable:
                    button_to_disable.config(state="normal")
                self.button_states[button_key] = False
                print(f"DEBUG: 按钮 {button_name} 状态已重置")
            
            self.root.after(500, reset_button)
    
    def send_click_button(self, button_name):
        """发送单击指令（仅用于其他按键，A-H已由智能按键处理）"""
        # A-H按键现在由智能按键处理，此方法仅用于其他按键
        if button_name in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']:
            print(f"警告: {button_name} 按键应使用智能按键功能")
            return
        
        # 创建唯一的按钮标识符
        button_key = f"click_{button_name}"
        
        # 检查按钮是否正在处理中
        if self.button_states.get(button_key, False):
            print(f"DEBUG: 单击按钮 {button_name} 正在处理中，忽略重复点击")
            return
        
        # 设置按钮为处理中状态
        self.button_states[button_key] = True
        
        try:
            client = self.get_selected_client()
            if not client:
                messagebox.showwarning("警告", "请先选择客户端")
                return
            
            # 发送单击指令
            success = self.controller.send_click_button(client, button_name)
            if success:
                self.add_log_message(f"向 {client} 发送单击指令: {button_name}", "success")
            else:
                self.add_log_message(f"向 {client} 发送单击指令失败: {button_name}", "error")
        except Exception as e:
            self.add_log_message(f"发送单击指令时出错: {e}", "error")
        finally:
            # 0.5秒后清除状态
            def reset_button():
                self.button_states[button_key] = False
                print(f"DEBUG: 单击按钮 {button_name} 状态已重置")
            
            self.root.after(500, reset_button)
    
    def _find_button_object(self, button_name, button_type):
        """查找对应的按钮对象"""
        if button_type == "long_press":
            if button_name in ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听']:
                button_index = ['I', 'J', 'K', 'L', 'M', 'N', '胡', '听'].index(button_name)
                if hasattr(self, 'other1_buttons') and button_index < len(self.other1_buttons):
                    return self.other1_buttons[button_index]
            elif button_name in ['吃', '碰', '杠', '得分', '小', '倍', '大', '押']:
                button_index = ['吃', '碰', '杠', '得分', '小', '倍', '大', '押'].index(button_name)
                if hasattr(self, 'other2_buttons') and button_index < len(self.other2_buttons):
                    return self.other2_buttons[button_index]
            elif button_name == '开始':
                return getattr(self, 'start_game_button', None)
        
        return None
    
    def query_gift(self):
        """查询礼品"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x05, 0x01):
            messagebox.showerror("错误", "发送查询礼品指令失败")
    
    def cow_mode_start(self):
        """套牛模式开始"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x06, 0x01, [0x01]):
            messagebox.showerror("错误", "发送套牛模式开始指令失败")
    
    def cow_mode_clear(self):
        """套牛模式故障清除"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x07, 0x01, [0x01]):
            messagebox.showerror("错误", "发送套牛模式故障清除指令失败")
    
    def cow_request_gift(self):
        """套牛模式请求礼品"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x0B, 0x01):
            messagebox.showerror("错误", "发送套牛模式请求礼品指令失败")
    
    def clear_settlement(self):
        """清零指令"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x0A, 0x01, [0xFF]):
            messagebox.showerror("错误", "发送清零指令失败")
    
    def return_ticket(self):
        """退彩票指令"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        if not self.controller.send_command(client, 0x0A, 0x01, [0xFE]):
            messagebox.showerror("错误", "发送退彩票指令失败")
    
    def update_interface_list(self):
        """更新网络接口列表"""
        interfaces = self.get_network_interfaces()
        interface_list = ["0.0.0.0 (所有接口)"] + interfaces
        self.interface_combo['values'] = interface_list
    
    def get_network_interfaces(self):
        """获取网络接口列表"""
        interfaces = []
        try:
            if platform.system() == "Darwin":  # macOS
                # 使用ifconfig命令获取网络接口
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
                                    interfaces.append(f"{ip} ({current_interface})")
            elif platform.system() == "Linux":
                # Linux系统使用ip命令
                result = subprocess.run(['ip', 'addr', 'show'], capture_output=True, text=True)
                if result.returncode == 0:
                    lines = result.stdout.split('\n')
                    current_interface = None
                    for line in lines:
                        if line.strip().startswith('inet ') and current_interface:
                            parts = line.strip().split()
                            if len(parts) >= 2:
                                ip = parts[1].split('/')[0]
                                if ip != '127.0.0.1':
                                    interfaces.append(f"{ip} ({current_interface})")
                        elif ':' in line and not line.startswith(' '):
                            current_interface = line.split(':')[1].strip()
            else:
                # Windows或其他系统
                try:
                    # 获取本机IP地址
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.connect(("8.8.8.8", 80))
                    local_ip = s.getsockname()[0]
                    s.close()
                    interfaces.append(f"{local_ip} (本地网络)")
                except:
                    pass
        except Exception as e:
            print(f"获取网络接口失败: {e}")
            # 备用方法
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
                interfaces.append(f"{local_ip} (本地网络)")
            except:
                pass
        
        return interfaces
    
    def on_interface_selected(self, event):
        """网络接口选择事件"""
        selected = self.interface_var.get()
        if selected.startswith("0.0.0.0"):
            self.host_var.set("0.0.0.0")
        else:
            # 提取IP地址
            ip = selected.split(" ")[0]
            self.host_var.set(ip)
    
    def on_response_received(self, client_id, command_id=None, command_type=None, data=None, connected=None, hex_sent=None, hex_received=None, raw_data=None):
        """处理从控制器收到的响应"""
        if connected is not None:
            # 连接状态变化
            self.log_connection(client_id, connected)
        elif hex_sent is not None:
            # 发送了指令
            self.log_command_with_hex(client_id, command_id, command_type, data, hex_sent)
        elif hex_received is not None:
            # 收到数据
            self.log_response_with_hex(client_id, command_id, command_type, data, hex_received)
            
            # 检查是否是退币相关的响应
            if command_id == 0x0A and command_type == 0x03:
                # 这是结算指令的响应，包含退币信息
                self.add_log_message(f"检测到退币响应：指令ID=0x{command_id:02X}, 类型=0x{command_type:02X}", "info")
                if data:
                    self.process_return_coin_response(client_id, data)
                else:
                    self.add_log_message("退币响应数据为空", "error")
    
    def on_client_selected(self, event):
        """客户端选择变化事件"""
        selected_client = self.client_var.get()
        print(f"DEBUG: 客户端选择事件触发: '{selected_client}'")  # 调试信息
        
        if selected_client and selected_client.strip():
            # 验证选择的客户端是否有效
            connected_clients = self.controller.get_connected_clients()
            if selected_client in connected_clients:
                self.connection_status_var.set(f"已选择: {selected_client}")
                self.add_log_message(f"选择客户端: {selected_client}", "info")
                print(f"DEBUG: 成功选择客户端: {selected_client}")
            else:
                # 选择的客户端无效
                self.connection_status_var.set("选择的客户端已断开")
                self.add_log_message(f"警告: 选择的客户端 {selected_client} 已断开连接", "error")
                print(f"DEBUG: 无效的客户端选择: {selected_client}")
        else:
            self.connection_status_var.set("未选择客户端")
            print("DEBUG: 未选择任何客户端")
    
    def test_client_connection(self):
        """测试选中客户端的连接"""
        client = self.get_selected_client()
        if not client:
            messagebox.showwarning("警告", "请先选择客户端")
            return
        
        # 发送一个简单的测试指令（获取下位机ID）
        if self.controller.send_command(client, 0x01, 0x01):
            messagebox.showinfo("测试", f"已向 {client} 发送测试指令")
        else:
            messagebox.showerror("错误", f"无法向 {client} 发送测试指令")
    
    def process_messages(self):
        """处理消息队列中的UI更新请求"""
        current_time = time.time()
        
        # 控制更新频率，避免过于频繁的UI更新
        if current_time - self.last_ui_update < self.ui_update_interval:
            # 如果距离上次更新时间太短，延迟处理
            self.root.after(int(self.ui_update_interval * 1000), self.process_messages)
            return
        
        try:
            messages_processed = 0
            while messages_processed < 10:  # 每次最多处理10条消息
                try:
                    # 非阻塞方式获取消息
                    message = self.message_queue.get_nowait()
                    if message['type'] == 'log':
                        self._add_log_message(message['data'], message.get('log_type', 'info'))
                    elif message['type'] == 'update_clients':
                        self._update_client_list_ui(message['data'])
                    elif message['type'] == 'update_status':
                        self._update_status_ui(message['data'])
                    elif message['type'] == 'return_coin_success':
                        self._handle_return_coin_success(message['data'])
                    elif message['type'] == 'restart_return_coin':
                        self._handle_restart_return_coin(message['data'])
                    messages_processed += 1
                except queue.Empty:
                    break
        except Exception as e:
            print(f"处理消息时出错: {e}")
        
        self.last_ui_update = current_time
        
        # 每50ms处理一次消息（提高响应速度）
        self.root.after(50, self.process_messages)
    
    def add_log_message(self, message, log_type="info"):
        """添加日志消息（线程安全）"""
        self.message_queue.put({
            'type': 'log',
            'data': message,
            'log_type': log_type
        })
    
    def _add_log_message(self, message, log_type="info"):
        """实际的日志显示方法"""
        if not self.should_show_log(log_type):
            return
            
        timestamp = time.strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        # 限制日志长度，避免内存占用过大
        current_text = self.log_text.get(1.0, tk.END)
        if len(current_text) > 30000:  # 降低到30KB，减少内存占用
            # 删除前一半的内容
            lines = current_text.split('\n')
            if len(lines) > 500:  # 如果超过500行，删除前250行
                self.log_text.delete(1.0, "251.0")
        
        self.log_text.insert(tk.END, log_entry)
        
        # 自动滚动（减少滚动频率）
        if self.auto_scroll and len(current_text) < 10000:  # 只在日志较少时自动滚动
            self.log_text.see(tk.END)
    
    def _update_client_list_ui(self, clients):
        """线程安全的客户端列表更新"""
        print(f"DEBUG: 更新客户端列表UI: {clients}")  # 调试信息
        
        # 保存当前选中的客户端
        current_selection = self.client_var.get()
        print(f"DEBUG: 当前选择: '{current_selection}'")  # 调试信息
        
        # 更新下拉框的值列表
        self.client_combo['values'] = tuple(clients)  # 使用tuple确保稳定性
        
        # 更新连接状态显示和选择逻辑
        if clients:
            # 检查当前选择是否仍然有效
            if current_selection and current_selection in clients:
                # 保持当前选择
                self.client_var.set(current_selection)
                self.connection_status_var.set(f"已连接 ({len(clients)}个客户端)")
                print(f"DEBUG: 保持选择: {current_selection}")  # 调试信息
            else:
                # 如果当前选择无效或为空，选择第一个客户端
                first_client = clients[0]
                self.client_var.set(first_client)
                self.connection_status_var.set(f"已连接 ({len(clients)}个客户端)")
                print(f"DEBUG: 选择第一个客户端: {first_client}")  # 调试信息
                
                # 触发选择事件
                self.add_log_message(f"自动选择客户端: {first_client}", "info")
        else:
            # 没有客户端连接
            self.client_var.set("")
            self.connection_status_var.set("未连接")
            print("DEBUG: 没有连接的客户端")  # 调试信息
    
    def _update_status_ui(self, status_data):
        """线程安全的状态更新"""
        if 'status' in status_data:
            self.status_var.set(status_data['status'])
        if 'start_button' in status_data:
            self.start_button.config(state=status_data['start_button'])
        if 'stop_button' in status_data:
            self.stop_button.config(state=status_data['stop_button'])
    
    def _handle_return_coin_success(self, data):
        """线程安全的退币成功处理"""
        try:
            coin_count = data['coin_count']
            original_count = data['original_count']
            
            # 更新状态显示
            self.return_coin_status_var.set(f"退币成功！退回 {coin_count} 个币")
            
            # 更新界面显示
            self.coin_count = max(0, original_count - coin_count)
            self.coin_count_var.set(str(self.coin_count))
            
            # 停止退币流程
            self.stop_return_coin_process()
            
            # 显示成功消息 - 在主线程中安全执行
            messagebox.showinfo("退币成功", f"成功退回 {coin_count} 个币\n原有币数：{original_count}\n剩余币数：{self.coin_count}")
            
        except Exception as e:
            self.add_log_message(f"处理退币成功消息时出错: {e}", "error")
    
    def _handle_restart_return_coin(self, data):
        """线程安全的重新开始退币流程处理"""
        try:
            client_id = data['client_id']
            self.restart_return_coin_process(client_id)
        except Exception as e:
            self.add_log_message(f"重新开始退币流程时出错: {e}", "error")

def main():
    root = tk.Tk()
    app = GameControlGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main() 