from flask import Flask, jsonify, request
from flask_cors import CORS
import random
import time
import threading
from datetime import datetime
import requests  # 用于调用5001的提交接口

app = Flask(__name__)
CORS(app, origins=["http://10.34.54.218:5500"], supports_credentials=True)
#接口地址
# 全局存储最新模拟数据
latest_data = {
    "heart_rate": 80,
    "oxygen": 98,
    "systolic": 120,
    "diastolic": 80,
    "temp": 36.5,
    "create_time": ""
}

# 模拟数据生成线程
def data_generator():
    global latest_data
    while True:
        # 生成模拟数据（保持原有规则）
        latest_data["heart_rate"] = random.randint(65, 90)
        latest_data["oxygen"] = random.randint(95, 99)
        latest_data["systolic"] = random.randint(110, 130)
        latest_data["diastolic"] = random.randint(70, 80)
        latest_data["temp"] = round(random.uniform(36.1, 36.7), 1)
        latest_data["create_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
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
            "http://10.34.54.218:5001/submit-health-data",#接口地址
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
    print("✅ 模拟数据服务已启动：http://10.34.54.218:5000")#接口地址
    app.run(host="10.34.54.218", port=5000, debug=False)#接口地址