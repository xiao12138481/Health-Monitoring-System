from flask import Flask, jsonify, request
from flask_cors import CORS
import random
import time
import threading
from datetime import datetime
import requests  # 用于调用5001的提交接口
import socket  # 新增：导入socket模块
app = Flask(__name__)


# ========== 新增：自动获取本机内网IP函数 ==========
def get_local_ip():
    """
    自动获取本机内网IPv4地址（优先非回环、非虚拟机地址）
    """
    try:
        # 方法1：通过连接外部地址（不实际发送数据）获取本机出口IP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # 连接谷歌DNS（仅用于获取出口IP，无数据传输）
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        # 方法2：遍历所有网卡，获取非回环的内网IP
        ip_list = []
        for addr in socket.getaddrinfo(socket.gethostname(), None):
            if addr[0] == socket.AF_INET and not addr[4][0].startswith("127."):
                ip_list.append(addr[4][0])
        # 过滤掉虚拟机/docker常用的IP段（可选，根据你的环境调整）
        valid_ips = [
            ip for ip in ip_list 
            if not ip.startswith(("172.", "192.168.", "100."))  # 可根据需要调整过滤规则
        ]
        if valid_ips:
            return valid_ips[0]
        elif ip_list:
            return ip_list[0]
        else:
            return "127.0.0.1"  # 兜底：回环地址





# ========== 全局常量：统一IP地址（只需要改这里） ==========
SERVER_IP = get_local_ip()  # 自动获取，替代硬编码



# ========== 全局常量：统一IP地址（只需要改这里） ==========
#SERVER_IP = "10.87.37.185"#统一修改这里，确保simulate.py\app.py和config.js一致
# 前端端口
FRONT_PORT = "5500"
# 后端业务服务端口
BACKEND_PORT = "5001"

# 拼接完整前端地址
FRONT_URL = f"http://{SERVER_IP}:{FRONT_PORT}"

CORS(
    app,
    origins=[FRONT_URL,"http://localhost:5500","http://127.0.0.1:5500"],  # 前端运行的地址（VSCode Live Server默认5500）
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization"]  # 明确允许content-type头
)
#接口地址
# 运动状态：#1-静止 #2-运动 #3-睡眠
status = 3
# sleep_time = random.randint(3, 20)  # 模拟睡眠时间
sleep_time = 4 #剩余睡眠时间
deep_sleep_time = 2  # 深睡时间占总睡眠时间的一半
x = 0
y = 0
# 全局存储最新模拟数据
latest_data = {
    "heart_rate": 80,
    "oxygen": 98,
    "systolic": 120,
    "diastolic": 80,
    "temp": 36.5,
    "create_time": "",
    "step_count": 0,
    "body_movements": "",
    "totalMoveCount": 0,
    "x": 0,
    "y": 0
}

# 模拟数据生成线程
def data_generator():
    global latest_data,status, sleep_time,deep_sleep_time, x, y
    while True:
        MovementP = random.randint(1, 100)
        latest_data["heart_rate"] = random.randint(65, 90)
        latest_data["oxygen"] = random.randint(95, 99)
        latest_data["systolic"] = random.randint(110, 130)
        latest_data["diastolic"] = random.randint(70, 80)
        latest_data["temp"] = round(random.uniform(36.1, 36.7), 1)
        latest_data["create_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        latest_data["body_movements"] = 2  # 非睡眠状态身体大幅移动
        latest_data["x"] = latest_data["x"]  # 坐标默认不变化
        latest_data["y"] = latest_data["y"]
        if status == 2:  # 运动 - 优化步数增长逻辑
            # 运动时随机增加5-10步（更贴近真实步行）
            latest_data["step_count"] += random.randint(5, 10)
            latest_data["x"] += random.randint(-1, 1)  # 随机改变x坐标
            latest_data["y"] += random.randint(-1, 1)  # 随机改变y坐标
        elif status == 1: # 静止  # 非运动/非睡眠状态，步数停止增长
            # 静止状态步数不增加
            pass
        elif status == 3:  # 睡眠
            if MovementP < 40:
                latest_data["totalMoveCount"] += 1
            latest_data["heart_rate"] = random.randint(60, 70)  # 睡眠时心率更低
            sleep_time -= 1
            if sleep_time > deep_sleep_time:
                latest_data["body_movements"] = 1  # 浅睡期身体不动
            elif sleep_time > 0 and sleep_time <= deep_sleep_time:
                latest_data["body_movements"] = 0  # 深睡期身体不动
            if sleep_time <= 0:
                # 睡眠结束，重置状态
                status = 3  # 回到静止状态
                sleep_time = 4  # 重置睡眠时间
                deep_sleep_time = 2  # 深睡时间占总睡眠时间的一半
                latest_data["totalMoveCount"] = 0
        time.sleep(3)

# 启动生成线程
threading.Thread(target=data_generator, daemon=True).start()

# 接口1：获取最新模拟数据（无需登录）
@app.route("/mock/latest-health-data", methods=["GET"])
def get_latest_mock_data():
    return jsonify({
        "status": "success",
        "code": 200,
        "message": "获取模拟数据成功",
        "data": latest_data
    })

# 接口2：提交模拟数据到5001的业务接口（需要转发token）
@app.route("/mock/submit-health-data", methods=["POST"])
def submit_mock_data():
    try:
        # 获取前端传入的token（用于5001接口的登录校验）
        token = request.headers.get("Authorization")
        if not token:
            return jsonify({
                "status": "error",
                "code": 401,
                "message": "缺少登录令牌"
            }), 401

        # 转发数据到5001的业务接口
        res = requests.post(
            f"http://{SERVER_IP}:5001/submit-health-data",#接口地址
            json=latest_data,
            headers={"Authorization": token},
            timeout=5
        )
        return jsonify(res.json()), res.status_code

    except Exception as e:
        return jsonify({
            "status": "error",
            "code": 500,
            "message": f"转发模拟数据失败：{str(e)}"
        }), 500

if __name__ == "__main__":
    print(f"✅ 模拟数据服务已启动：http://{SERVER_IP}:5001")#接口地址
    app.run(host='0.0.0.0', port=5001, debug=True)#接口地址