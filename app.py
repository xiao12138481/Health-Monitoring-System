# -*- coding: utf-8 -*-
from flask import Flask, request, jsonify, g
from flask_cors import CORS
import pymysql
from pymysql.cursors import DictCursor
import jwt
import datetime
from functools import wraps
import socket  # 新增：导入socket模块
# ===================== 1. 应用初始化 & 全局配置 =====================
app = Flask(__name__)


# ========== 自动获取本机内网IP函数 ==========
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
#SERVER_IP = "10.87.37.185"#统一修改这里，确保simulate.py\app.py和config.js一致
# 前端端口
FRONT_PORT = "5500"
# 后端业务服务端口
BACKEND_PORT = "5000"

# 拼接完整前端地址
FRONT_URL = f"http://{SERVER_IP}:{FRONT_PORT}"

CORS(
    app,
    origins=[FRONT_URL, "http://localhost:5500", "http://127.0.0.1:5500"],  # 前端运行的地址（VSCode Live Server默认5500）
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization"]  # 明确允许content-type头
)
# ---------------------- MySQL 数据库配置 ----------------------
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 3306,
    "user": "root",
    "password": "",  # 替换为你的MySQL密码
    "database": "health_monitor",
    "charset": "utf8mb4"
}

# ---------------------- JWT 令牌配置 ----------------------
JWT_SECRET_KEY = "health_monitor_system_2026"
JWT_EXPIRE_HOURS = 24

# ===================== 2. 通用工具函数 =====================
def get_db_conn():
    """获取数据库连接和游标"""
    conn = pymysql.connect(**DB_CONFIG)
    cursor = conn.cursor(cursor=DictCursor)
    return conn, cursor

def make_response(status: str, code: int, message: str, data=None):
    """统一响应格式"""
    return jsonify({
        "status": status,
        "code": code,
        "message": message,
        "data": data
    })

def login_required(func):
    """普通用户登录校验装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return make_response("error", 401, "未登录，请先登录系统"), 401

        try:
            token = auth_header.split(" ")[1]
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
            g.user_id = payload["user_id"]
        except jwt.ExpiredSignatureError:
            return make_response("error", 401, "登录已过期，请重新登录"), 401
        except jwt.InvalidTokenError:
            return make_response("error", 401, "无效的登录令牌，请重新登录"), 401

        return func(*args, **kwargs)
    return wrapper

def admin_required(func):
    """管理员权限校验装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return make_response("error", 401, "未登录管理员账号，请先登录"), 401

        try:
            token = auth_header.split(" ")[1]
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
            g.manager_id = payload["manager_id"]
        except jwt.ExpiredSignatureError:
            return make_response("error", 401, "管理员登录已过期，请重新登录"), 401
        except jwt.InvalidTokenError:
            return make_response("error", 401, "无效的管理员登录令牌，请重新登录"), 401

        return func(*args, **kwargs)
    return wrapper

# ===================== 3. 业务接口 =====================
# ---------------------- 3.1 普通用户认证接口 ----------------------
@app.route("/login", methods=["POST"])
def login():
    """普通用户登录接口"""
    try:
        req_data = request.json
        username = req_data.get("username")
        password = req_data.get("password")

        if not username or not password:
            return make_response("error", 400, "账号和密码不能为空"), 400

        conn, cursor = get_db_conn()
        sql = "SELECT id, username FROM tb_user WHERE username = %s AND password = %s"
        cursor.execute(sql, (username, password))
        user_info = cursor.fetchone()

        if not user_info:
            check_sql = "SELECT id FROM tb_user WHERE username = %s"
            cursor.execute(check_sql, (username,))
            exist_user = cursor.fetchone()
            if not exist_user:
                msg = "无该用户，请先注册账号"
            else:
                msg = "账号密码不匹配，请重新输入"
            conn.close()
            return make_response("error", 401, msg), 401

        payload = {
            "user_id": user_info["id"],
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=JWT_EXPIRE_HOURS)
        }
        token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
        conn.close()

        return make_response(
            "success",
            200,
            "登录成功",
            {
                "user_id": user_info["id"],
                "username": user_info["username"],
                "token": token
            }
        )

    except Exception as e:
        return make_response("error", 500, f"服务器异常：{str(e)}"), 500

@app.route("/register", methods=["POST"])
def register():
    """普通用户注册接口（自动用全局默认阈值初始化）"""
    try:
        req_data = request.json
        username = req_data.get("username")
        password = req_data.get("password")

        if not username or not password:
            return make_response("error", 400, "账号和密码不能为空"), 400

        conn, cursor = get_db_conn()

        check_user_sql = "SELECT id FROM tb_user WHERE username = %s"
        cursor.execute(check_user_sql, (username,))
        if cursor.fetchone():
            conn.close()
            return make_response("error", 400, "该账号已存在，请更换账号"), 400

        insert_user_sql = "INSERT INTO tb_user(username, password) VALUES (%s, %s)"
        cursor.execute(insert_user_sql, (username, password))
        new_user_id = cursor.lastrowid

        # 从全局配置获取默认阈值
        cursor.execute("SELECT name, min_value, max_value FROM tb_global_threshold_config WHERE status = 'enable'")
        global_configs = cursor.fetchall()
        heart_min = next(c["min_value"] for c in global_configs if c["name"] == "心率")
        heart_max = next(c["max_value"] for c in global_configs if c["name"] == "心率")
        oxygen_min = next(c["min_value"] for c in global_configs if c["name"] == "血氧")
        oxygen_max = next(c["max_value"] for c in global_configs if c["name"] == "血氧")
        systolic_min = next(c["min_value"] for c in global_configs if c["name"] == "收缩压")
        systolic_max = next(c["max_value"] for c in global_configs if c["name"] == "收缩压")
        diastolic_min = next(c["min_value"] for c in global_configs if c["name"] == "舒张压")
        diastolic_max = next(c["max_value"] for c in global_configs if c["name"] == "舒张压")
        temp_min = next(c["min_value"] for c in global_configs if c["name"] == "体温")
        temp_max = next(c["max_value"] for c in global_configs if c["name"] == "体温")

        # 初始化用户阈值（默认标记为非自定义）
        init_threshold_sql = """
        INSERT INTO tb_threshold(
            user_id, heart_min, heart_max, oxygen_min, oxygen_max,
            systolic_min, systolic_max, diastolic_min, diastolic_max, temp_min, temp_max, is_custom
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
        """
        cursor.execute(init_threshold_sql, (new_user_id, heart_min, heart_max, oxygen_min, oxygen_max,
                                            systolic_min, systolic_max, diastolic_min, diastolic_max,
                                            temp_min, temp_max))

        conn.commit()
        conn.close()
        return make_response("success", 200, "账号注册成功，可以正常登录")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"注册失败：{str(e)}"), 500

@app.route("/update-pwd", methods=["POST"])
@login_required
def update_pwd():
    """修改用户密码接口"""
    try:
        user_id = g.user_id
        req_data = request.json
        old_pwd = req_data.get("oldPwd")
        new_pwd = req_data.get("newPwd")

        if not old_pwd or not new_pwd:
            return make_response("error", 400, "原密码和新密码不能为空"), 400

        if len(new_pwd) < 4:
            return make_response("error", 400, "新密码长度不能少于4位"), 400

        conn, cursor = get_db_conn()

        query_sql = "SELECT password FROM tb_user WHERE id = %s"
        cursor.execute(query_sql, (user_id,))
        user = cursor.fetchone()

        if not user:
            conn.close()
            return make_response("error", 404, "用户不存在"), 404

        if user["password"] != old_pwd:
            conn.close()
            return make_response("error", 400, "原密码输入错误"), 400

        update_sql = "UPDATE tb_user SET password = %s WHERE id = %s"
        cursor.execute(update_sql, (new_pwd, user_id))
        conn.commit()
        conn.close()

        return make_response("success", 200, "密码修改成功，请重新登录")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"密码修改失败：{str(e)}"), 500

# ---------------------- 3.2 管理员认证接口 ----------------------
@app.route("/admin/login", methods=["POST"])
def admin_login():
    """管理员登录接口"""
    try:
        req_data = request.json
        username = req_data.get("username")
        password = req_data.get("password")

        if not username or not password:
            return make_response("error", 400, "账号和密码不能为空"), 400

        conn, cursor = get_db_conn()
        sql = "SELECT id, username FROM tb_manager WHERE username = %s AND password = %s"
        cursor.execute(sql, (username, password))
        manager_info = cursor.fetchone()

        if not manager_info:
            check_sql = "SELECT id FROM tb_manager WHERE username = %s"
            cursor.execute(check_sql, (username,))
            exist_manager = cursor.fetchone()
            if not exist_manager:
                msg = "管理员账号不存在"
            else:
                msg = "管理员账号密码不匹配"
            conn.close()
            return make_response("error", 401, msg), 401

        payload = {
            "manager_id": manager_info["id"],
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=JWT_EXPIRE_HOURS)
        }
        token = jwt.encode(payload, JWT_SECRET_KEY, algorithm="HS256")
        conn.close()

        return make_response(
            "success",
            200,
            "管理员登录成功",
            {
                "manager_id": manager_info["id"],
                "username": manager_info["username"],
                "token": token
            }
        )

    except Exception as e:
        return make_response("error", 500, f"服务器异常：{str(e)}"), 500

# ---------------------- 3.3 管理员用户管理接口 ----------------------
@app.route("/admin/users", methods=["GET"])
@admin_required
def get_user_list():
    """分页获取用户列表（支持用户名查询）"""
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 10))
        offset = (page - 1) * page_size
        search_username = request.args.get("username", "")

        conn, cursor = get_db_conn()

        # 构造查询SQL
        data_sql = """
        SELECT id, username, password, create_time
        FROM tb_user
        """
        count_sql = "SELECT COUNT(*) AS total FROM tb_user"
        sql_params = []

        if search_username:
            data_sql += " WHERE username LIKE %s"
            count_sql += " WHERE username LIKE %s"
            sql_params.append(f"%{search_username}%")

        data_sql += " ORDER BY id ASC LIMIT %s, %s"
        sql_params.extend([offset, page_size])

        # 执行查询
        cursor.execute(data_sql, sql_params)
        user_list = cursor.fetchall()

        # 格式化时间
        for user in user_list:
            if user.get("create_time"):
                user["create_time"] = user["create_time"].strftime("%Y-%m-%d %H:%M:%S")

        # 查询总数
        cursor.execute(count_sql, [f"%{search_username}%"] if search_username else [])
        total = cursor.fetchone()["total"]
        total_pages = (total + page_size - 1) // page_size

        conn.close()

        return make_response(
            "success",
            200,
            "查询用户列表成功",
            {
                "list": user_list,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }
        )

    except Exception as e:
        return make_response("error", 500, f"查询用户列表失败：{str(e)}"), 500

@app.route("/admin/add-user", methods=["POST"])
@admin_required
def add_user():
    """管理员新增普通用户（自动用全局默认阈值初始化）"""
    try:
        req_data = request.json
        username = req_data.get("username")
        password = req_data.get("password")

        if not username or not password:
            return make_response("error", 400, "用户名和密码不能为空"), 400
        if len(password) < 4:
            return make_response("error", 400, "密码长度不能少于4位"), 400

        conn, cursor = get_db_conn()

        # 检查用户名是否存在
        check_sql = "SELECT id FROM tb_user WHERE username = %s"
        cursor.execute(check_sql, (username,))
        if cursor.fetchone():
            conn.close()
            return make_response("error", 400, "用户名已存在"), 400

        # 插入新用户
        insert_sql = "INSERT INTO tb_user(username, password) VALUES (%s, %s)"
        cursor.execute(insert_sql, (username, password))
        new_user_id = cursor.lastrowid

        # 从全局配置获取默认阈值
        cursor.execute("SELECT name, min_value, max_value FROM tb_global_threshold_config WHERE status = 'enable'")
        global_configs = cursor.fetchall()
        heart_min = next(c["min_value"] for c in global_configs if c["name"] == "心率")
        heart_max = next(c["max_value"] for c in global_configs if c["name"] == "心率")
        oxygen_min = next(c["min_value"] for c in global_configs if c["name"] == "血氧")
        oxygen_max = next(c["max_value"] for c in global_configs if c["name"] == "血氧")
        systolic_min = next(c["min_value"] for c in global_configs if c["name"] == "收缩压")
        systolic_max = next(c["max_value"] for c in global_configs if c["name"] == "收缩压")
        diastolic_min = next(c["min_value"] for c in global_configs if c["name"] == "舒张压")
        diastolic_max = next(c["max_value"] for c in global_configs if c["name"] == "舒张压")
        temp_min = next(c["min_value"] for c in global_configs if c["name"] == "体温")
        temp_max = next(c["max_value"] for c in global_configs if c["name"] == "体温")

        # 初始化用户阈值
        init_threshold_sql = """
        INSERT INTO tb_threshold(
            user_id, heart_min, heart_max, oxygen_min, oxygen_max,
            systolic_min, systolic_max, diastolic_min, diastolic_max, temp_min, temp_max, is_custom
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
        """
        cursor.execute(init_threshold_sql, (new_user_id, heart_min, heart_max, oxygen_min, oxygen_max,
                                            systolic_min, systolic_max, diastolic_min, diastolic_max,
                                            temp_min, temp_max))

        conn.commit()
        conn.close()

        return make_response("success", 200, "用户新增成功")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"新增用户失败：{str(e)}"), 500

@app.route("/admin/delete-user", methods=["POST"])
@admin_required
def delete_user():
    """管理员删除用户"""
    try:
        req_data = request.json
        user_id = req_data.get("user_id")

        if not user_id:
            return make_response("error", 400, "用户ID不能为空"), 400

        conn, cursor = get_db_conn()

        # 级联删除相关数据
        cursor.execute("DELETE FROM tb_health_data WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM tb_threshold WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM tb_user WHERE id = %s", (user_id,))

        conn.commit()
        conn.close()

        return make_response("success", 200, "用户删除成功")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"删除用户失败：{str(e)}"), 500

# --------------- 新增：管理员修改普通用户密码 ---------------
@app.route("/admin/update-pwd", methods=["POST"])
@admin_required
def admin_update_user_pwd():
    """管理员后台修改用户密码"""
    try:
        req_data = request.json
        user_id = req_data.get("user_id")
        new_pwd = req_data.get("password")

        # 基础参数校验
        if not user_id or not new_pwd:
            return make_response("error", 400, "用户ID和新密码不能为空"), 400
        if len(str(new_pwd)) < 4:
            return make_response("error", 400, "密码长度不能少于4位"), 400

        conn, cursor = get_db_conn()

        # 先判断用户是否存在
        check_sql = "SELECT id FROM tb_user WHERE id = %s"
        cursor.execute(check_sql, (user_id,))
        if not cursor.fetchone():
            conn.close()
            return make_response("error", 404, "目标用户不存在"), 404

        # 更新密码
        update_sql = "UPDATE tb_user SET password = %s WHERE id = %s"
        cursor.execute(update_sql, (new_pwd, user_id))
        conn.commit()
        conn.close()

        return make_response("success", 200, "密码修改成功")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"密码修改失败：{str(e)}"), 500

# ---------------------- 3.4 管理员全局数据查看接口 ----------------------
@app.route("/admin/global-data", methods=["GET"])
@admin_required
def get_global_data():
    """获取所有用户的健康数据（支持按用户名查询）"""
    try:
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 10))
        username = request.args.get("username", "").strip()
        offset = (page - 1) * page_size

        conn, cursor = get_db_conn()

        # 构造关联查询SQL - 新增步数、行程、卡路里字段
        base_sql = """
        SELECT 
            hd.id,
            u.username,
            hd.heart_rate,
            hd.oxygen,
            hd.systolic,
            hd.diastolic,
            hd.temp,
            hd.steps,          
            hd.distance,       
            hd.calories,       
            hd.create_time
        FROM tb_health_data hd
        JOIN tb_user u ON hd.user_id = u.id
        """

        count_sql = """
        SELECT COUNT(*) AS total
        FROM tb_health_data hd
        JOIN tb_user u ON hd.user_id = u.id
        """

        params = []
        if username:
            base_sql += " WHERE u.username LIKE %s"
            count_sql += " WHERE u.username LIKE %s"
            params.append(f"%{username}%")

        base_sql += " ORDER BY hd.create_time DESC LIMIT %s, %s"
        params.extend([offset, page_size])

        # 执行查询
        cursor.execute(base_sql, params)
        data_list = cursor.fetchall()

        # 格式化时间
        for data in data_list:
            if data.get("create_time"):
                data["create_time"] = data["create_time"].strftime("%Y-%m-%d %H:%M:%S")

        # 查询总数
        cursor.execute(count_sql, [f"%{username}%"] if username else [])
        total = cursor.fetchone()["total"]
        total_pages = (total + page_size - 1) // page_size

        conn.close()

        return make_response(
            "success",
            200,
            "查询全局数据成功",
            {
                "list": data_list,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }
        )

    except Exception as e:
        return make_response("error", 500, f"查询全局数据失败：{str(e)}"), 500

# --------------- 新增：管理员全局睡眠数据查询（分页+用户名查询） ---------------
@app.route("/admin/sleep-data", methods=["GET"])
@admin_required
def get_admin_sleep_data():
    """管理员查看所有用户睡眠数据，支持分页、用户名模糊查询"""
    try:
        # 接收分页、查询参数
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 10))
        search_username = request.args.get("username", "").strip()
        offset = (page - 1) * page_size

        conn, cursor = get_db_conn()

        # 联表：睡眠记录 + 用户表，查询基础字段
        base_sql = """
        SELECT 
            sr.id,
            u.username,
            sr.sleep_start_time,
            sr.sleep_end_time,
            sr.deep_sleep_hour,
            sr.light_sleep_hour,
            sr.sleep_score,
            sr.create_time
        FROM sleep_record sr
        JOIN tb_user u ON sr.user_id = u.id
        """
        # 统计总条数SQL
        count_sql = """
        SELECT COUNT(*) AS total
        FROM sleep_record sr
        JOIN tb_user u ON sr.user_id = u.id
        """

        params = []
        # 拼接用户名模糊查询条件
        if search_username:
            base_sql += " WHERE u.username LIKE %s"
            count_sql += " WHERE u.username LIKE %s"
            params.append(f"%{search_username}%")

        # 分页排序
        base_sql += " ORDER BY sr.create_time DESC LIMIT %s, %s"
        params.extend([offset, page_size])

        # 执行查询
        cursor.execute(base_sql, params)
        sleep_list = cursor.fetchall()

        # 数据格式化：计算总睡眠时长、睡眠质量、时间格式化
        for item in sleep_list:
            # 1. 总睡眠时长 = 深睡 + 浅睡 (保留1位小数，和前端一致)
            total_duration = float(item["deep_sleep_hour"]) + float(item["light_sleep_hour"])
            item["sleep_duration"] = round(total_duration, 1)

            # 2. 入睡/醒来/记录时间 格式化
            if item.get("sleep_start_time"):
                item["sleep_start_time"] = item["sleep_start_time"].strftime("%Y-%m-%d %H:%M:%S")
            if item.get("sleep_end_time"):
                item["sleep_end_time"] = item["sleep_end_time"].strftime("%Y-%m-%d %H:%M:%S")
            if item.get("create_time"):
                item["create_time"] = item["create_time"].strftime("%Y-%m-%d %H:%M:%S")

            # 3. 根据睡眠评分 映射为【睡眠质量】文字
            score = int(item["sleep_score"])
            if score >= 90:
                item["sleep_quality"] = "优秀"
            elif score >= 70:
                item["sleep_quality"] = "良好"
            elif score >= 50:
                item["sleep_quality"] = "一般"
            else:
                item["sleep_quality"] = "较差"

        # 查询数据总条数 & 计算总页数
        count_params = [f"%{search_username}%"] if search_username else []
        cursor.execute(count_sql, count_params)
        total = cursor.fetchone()["total"]
        total_pages = (total + page_size - 1) // page_size

        conn.close()

        # 返回格式和用户列表、健康数据完全统一，前端直接适配
        return make_response(
            "success",
            200,
            "查询睡眠数据成功",
            {
                "list": sleep_list,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }
        )

    except Exception as e:
        return make_response("error", 500, f"查询睡眠数据失败：{str(e)}"), 500

# ---------------------- 3.5 健康数据相关接口 ----------------------
@app.route("/latest-health-data", methods=["GET"])
@login_required
def get_latest_health_data():
    """获取用户最新健康数据 - 新增步数、行程、卡路里"""
    try:
        user_id = g.user_id
        conn, cursor = get_db_conn()

        sql = """
        SELECT heart_rate, oxygen, systolic, diastolic, temp,
               steps, distance, calories, create_time  -- 新增三个字段
        FROM tb_health_data
        WHERE user_id = %s
        ORDER BY create_time DESC
        LIMIT 1
        """
        cursor.execute(sql, (user_id,))
        latest_data = cursor.fetchone()
        conn.close()

        if latest_data:
            return make_response("success", 200, "查询最新数据成功", latest_data)
        else:
            return make_response("success", 200, "暂无历史健康数据", None)

    except Exception as e:
        return make_response("error", 500, f"查询最新数据失败：{str(e)}"), 500

@app.route("/submit-health-data", methods=["POST"])
@login_required
def submit_health_data():
    """提交用户健康数据 - 新增步数、行程、卡路里参数校验和存储"""
    try:
        user_id = g.user_id
        req_data = request.json

        # 原有参数
        heart_rate = req_data.get("heart_rate")
        oxygen = req_data.get("oxygen")
        systolic = req_data.get("systolic")
        diastolic = req_data.get("diastolic")
        temp = req_data.get("temp")

        # 新增参数
        steps = req_data.get("steps")  # 步数（整数）
        distance = req_data.get("distance")  # 行程（公里，浮点数）
        calories = req_data.get("calories")  # 卡路里（千卡，浮点数）

        # 参数校验：新增字段不能为空
        if None in [heart_rate, oxygen, systolic, diastolic, temp, steps, distance, calories]:
            return make_response("error", 400, "参数不全，请检查数据（步数、行程、卡路里不能为空）"), 400

        # 新增参数类型和范围校验
        try:
            steps = int(steps)
            distance = float(distance)
            calories = float(calories)
            if steps < 0:
                return make_response("error", 400, "步数不能为负数"), 400
            if distance < 0:
                return make_response("error", 400, "行程不能为负数"), 400
            if calories < 0:
                return make_response("error", 400, "卡路里不能为负数"), 400
        except (ValueError, TypeError):
            return make_response("error", 400, "步数必须为整数，行程和卡路里必须为数字"), 400

        # 配置单用户数据存储上限
        DATA_LIMIT_PER_USER = 10
        conn, cursor = get_db_conn()

        try:
            # 检查数据条数，达到上限则删除最旧数据
            count_sql = "SELECT COUNT(*) AS total FROM tb_health_data WHERE user_id = %s"
            cursor.execute(count_sql, (user_id,))
            data_count = cursor.fetchone()["total"]

            if data_count >= DATA_LIMIT_PER_USER:
                delete_oldest_sql = """
                DELETE FROM tb_health_data 
                WHERE user_id = %s AND id = (
                    SELECT id FROM (
                        SELECT id FROM tb_health_data 
                        WHERE user_id = %s 
                        ORDER BY create_time ASC LIMIT 1
                    ) AS temp
                )
                """
                cursor.execute(delete_oldest_sql, (user_id, user_id))

            # 插入新数据 - 新增三个字段
            insert_sql = """
            INSERT INTO tb_health_data(
                user_id, heart_rate, oxygen, systolic, diastolic, temp,
                steps, distance, calories  -- 新增字段
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(insert_sql, (
                user_id, heart_rate, oxygen, systolic, diastolic, temp,
                steps, distance, calories  # 新增参数
            ))

            conn.commit()
            return make_response("success", 200, "数据提交成功")

        finally:
            conn.close()

    except Exception as e:
        try:
            if 'conn' in locals() and conn.open:
                conn.rollback()
                conn.close()
        except:
            pass
        return make_response("error", 500, f"数据提交失败：{str(e)}"), 500

@app.route("/health-data", methods=["GET"])
@login_required
def get_health_data():
    """分页获取用户健康数据 - 新增步数、行程、卡路里字段"""
    try:
        user_id = g.user_id
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 10))
        offset = (page - 1) * page_size

        conn, cursor = get_db_conn()

        data_sql = """
        SELECT id, heart_rate, oxygen, systolic, diastolic, temp,
               steps, distance, calories, create_time  -- 新增三个字段
        FROM tb_health_data
        WHERE user_id = %s
        ORDER BY create_time DESC
        LIMIT %s, %s
        """
        cursor.execute(data_sql, (user_id, offset, page_size))
        data_list = cursor.fetchall()

        count_sql = "SELECT COUNT(*) AS total FROM tb_health_data WHERE user_id = %s"
        cursor.execute(count_sql, (user_id,))
        total = cursor.fetchone()["total"]

        # 格式化时间
        for item in data_list:
            if item.get("create_time"):
                item["create_time"] = item["create_time"].strftime("%Y-%m-%d %H:%M:%S")

        conn.close()

        return make_response(
            "success",
            200,
            "查询成功",
            {
                "list": data_list,
                "total": total,
                "page": page,
                "page_size": page_size
            }
        )

    except Exception as e:
        return make_response("error", 500, f"查询历史数据失败：{str(e)}"), 500

# ---------------------- 3.6 用户个人阈值相关接口 ----------------------
@app.route("/threshold", methods=["GET"])
@login_required
def get_threshold():
    """获取用户健康阈值（增强版：带字段说明+默认值）"""
    try:
        user_id = g.user_id
        conn, cursor = get_db_conn()

        # 查询用户自定义阈值
        sql = """
        SELECT id, user_id, heart_min, heart_max, oxygen_min, oxygen_max,
               systolic_min, systolic_max, diastolic_min, diastolic_max,
               temp_min, temp_max, update_time
        FROM tb_threshold 
        WHERE user_id = %s
        """
        cursor.execute(sql, (user_id,))
        threshold_data = cursor.fetchone()
        conn.close()

        # 无自定义阈值时返回系统默认值（并补充字段说明）
        if not threshold_data:
            threshold_data = {
                "id": None,
                "user_id": user_id,
                "heart_min": 60,  # 心率最小值
                "heart_max": 100,  # 心率最大值
                "oxygen_min": 90,  # 血氧最小值
                "oxygen_max": 100,  # 血氧最大值
                "systolic_min": 90,  # 收缩压最小值
                "systolic_max": 140,  # 收缩压最大值
                "diastolic_min": 60,  # 舒张压最小值
                "diastolic_max": 90,  # 舒张压最大值
                "temp_min": 36.0,  # 体温最小值
                "temp_max": 37.5,  # 体温最大值
                "update_time": None  # 最后更新时间
            }
        else:
            # 格式化时间字段
            if threshold_data.get("update_time"):
                threshold_data["update_time"] = threshold_data["update_time"].strftime("%Y-%m-%d %H:%M:%S")

        # 补充阈值字段说明，提升前端易用性
        threshold_data["field_desc"] = {
            "heart_min": "心率最小值 (次/分钟)",
            "heart_max": "心率最大值 (次/分钟)",
            "oxygen_min": "血氧最小值 (%)",
            "oxygen_max": "血氧最大值 (%)",
            "systolic_min": "收缩压最小值 (mmHg)",
            "systolic_max": "收缩压最大值 (mmHg)",
            "diastolic_min": "舒张压最小值 (mmHg)",
            "diastolic_max": "舒张压最大值 (mmHg)",
            "temp_min": "体温最小值 (℃)",
            "temp_max": "体温最大值 (℃)",
            # 新增运动相关字段说明（虽然无阈值，但前端展示用）
            "steps": "步数 (步)",
            "distance": "行程 (公里)",
            "calories": "消耗卡路里 (千卡)"
        }

        return make_response(
            "success",
            200,
            "阈值查询成功",
            threshold_data
        )

    except Exception as e:
        return make_response("error", 500, f"查询阈值失败：{str(e)}"), 500

@app.route("/update-threshold", methods=["POST"])
@login_required
def update_threshold():
    """更新用户健康阈值（增强版：参数校验+UPSERT）"""
    try:
        user_id = g.user_id
        req_data = request.json

        # 1. 获取并校验参数（类型+范围）
        def validate_num(param_name, value, min_val, max_val, is_float=False):
            """通用参数校验函数"""
            if value is None:
                return False, f"{param_name}不能为空"
            try:
                val = float(value) if is_float else int(value)
                if not (min_val <= val <= max_val):
                    return False, f"{param_name}需在{min_val}-{max_val}范围内"
                return True, val
            except (ValueError, TypeError):
                return False, f"{param_name}必须为数字"

        # 各阈值参数校验规则
        validate_rules = [
            ("heart_min", req_data.get("heart_min"), 30, 100),  # 心率最小值范围
            ("heart_max", req_data.get("heart_max"), 60, 200),  # 心率最大值范围
            ("oxygen_min", req_data.get("oxygen_min"), 70, 100),  # 血氧最小值范围
            ("oxygen_max", req_data.get("oxygen_max"), 90, 100),  # 血氧最大值范围
            ("systolic_min", req_data.get("systolic_min"), 60, 120),  # 收缩压最小值范围
            ("systolic_max", req_data.get("systolic_max"), 90, 200),  # 收缩压最大值范围
            ("diastolic_min", req_data.get("diastolic_min"), 40, 80),  # 舒张压最小值范围
            ("diastolic_max", req_data.get("diastolic_max"), 60, 120),  # 舒张压最大值范围
            ("temp_min", req_data.get("temp_min"), 35.0, 37.0, True),  # 体温最小值范围（浮点）
            ("temp_max", req_data.get("temp_max"), 36.5, 42.0, True)  # 体温最大值范围（浮点）
        ]

        # 执行参数校验
        validated_params = {}
        for param_name, value, min_val, max_val, *is_float in validate_rules:
            is_float = is_float[0] if is_float else False
            success, res = validate_num(param_name, value, min_val, max_val, is_float)
            if not success:
                return make_response("error", 400, res), 400
            validated_params[param_name] = res

        # 额外校验：最小值 < 最大值
        if validated_params["heart_min"] >= validated_params["heart_max"]:
            return make_response("error", 400, "心率最小值必须小于最大值"), 400
        if validated_params["oxygen_min"] >= validated_params["oxygen_max"]:
            return make_response("error", 400, "血氧最小值必须小于最大值"), 400
        if validated_params["systolic_min"] >= validated_params["systolic_max"]:
            return make_response("error", 400, "收缩压最小值必须小于最大值"), 400
        if validated_params["diastolic_min"] >= validated_params["diastolic_max"]:
            return make_response("error", 400, "舒张压最小值必须小于最大值"), 400
        if validated_params["temp_min"] >= validated_params["temp_max"]:
            return make_response("error", 400, "体温最小值必须小于最大值"), 400

        # 2. 数据库操作（UPSERT：有则更新，无则插入）
        conn, cursor = get_db_conn()
        try:
            upsert_sql = """
            INSERT INTO tb_threshold (
                user_id, heart_min, heart_max, oxygen_min, oxygen_max,
                systolic_min, systolic_max, diastolic_min, diastolic_max,
                temp_min, temp_max, is_custom, update_time
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1, NOW())
            ON DUPLICATE KEY UPDATE
                heart_min = %s, heart_max = %s,
                oxygen_min = %s, oxygen_max = %s,
                systolic_min = %s, systolic_max = %s,
                diastolic_min = %s, diastolic_max = %s,
                temp_min = %s, temp_max = %s,
                is_custom = 1, update_time = NOW()
            """
            cursor.execute(
                upsert_sql,
                (
                    user_id,
                    validated_params["heart_min"], validated_params["heart_max"],
                    validated_params["oxygen_min"], validated_params["oxygen_max"],
                    validated_params["systolic_min"], validated_params["systolic_max"],
                    validated_params["diastolic_min"], validated_params["diastolic_max"],
                    validated_params["temp_min"], validated_params["temp_max"],
                    # 重复参数用于ON DUPLICATE KEY UPDATE
                    validated_params["heart_min"], validated_params["heart_max"],
                    validated_params["oxygen_min"], validated_params["oxygen_max"],
                    validated_params["systolic_min"], validated_params["systolic_max"],
                    validated_params["diastolic_min"], validated_params["diastolic_max"],
                    validated_params["temp_min"], validated_params["temp_max"]
                )
            )
            conn.commit()
            conn.close()

            return make_response("success", 200, "阈值配置更新成功（已标记为自定义）")
        except Exception as e:
            conn.rollback()
            conn.close()
            raise e

    except Exception as e:
        return make_response("error", 500, f"更新阈值失败：{str(e)}"), 500

@app.route("/reset-threshold", methods=["POST"])
@login_required
def reset_threshold():
    """重置用户阈值为系统默认值（取消自定义）"""
    try:
        user_id = g.user_id
        conn, cursor = get_db_conn()

        # 从全局配置获取默认值
        cursor.execute("SELECT name, min_value, max_value FROM tb_global_threshold_config WHERE status = 'enable'")
        global_configs = cursor.fetchall()
        heart_min = next(c["min_value"] for c in global_configs if c["name"] == "心率")
        heart_max = next(c["max_value"] for c in global_configs if c["name"] == "心率")
        oxygen_min = next(c["min_value"] for c in global_configs if c["name"] == "血氧")
        oxygen_max = next(c["max_value"] for c in global_configs if c["name"] == "血氧")
        systolic_min = next(c["min_value"] for c in global_configs if c["name"] == "收缩压")
        systolic_max = next(c["max_value"] for c in global_configs if c["name"] == "收缩压")
        diastolic_min = next(c["min_value"] for c in global_configs if c["name"] == "舒张压")
        diastolic_max = next(c["max_value"] for c in global_configs if c["name"] == "舒张压")
        temp_min = next(c["min_value"] for c in global_configs if c["name"] == "体温")
        temp_max = next(c["max_value"] for c in global_configs if c["name"] == "体温")

        # 更新为默认值并取消自定义标记
        update_sql = """
        UPDATE tb_threshold SET
            heart_min = %s, heart_max = %s,
            oxygen_min = %s, oxygen_max = %s,
            systolic_min = %s, systolic_max = %s,
            diastolic_min = %s, diastolic_max = %s,
            temp_min = %s, temp_max = %s,
            is_custom = 0, update_time = NOW()
        WHERE user_id = %s
        """
        cursor.execute(update_sql, (heart_min, heart_max, oxygen_min, oxygen_max,
                                    systolic_min, systolic_max, diastolic_min, diastolic_max,
                                    temp_min, temp_max, user_id))
        conn.commit()
        conn.close()

        return make_response("success", 200, "已重置为系统默认阈值")

    except Exception as e:
        if 'conn' in locals():
            conn.rollback()
            conn.close()
        return make_response("error", 500, f"重置阈值失败：{str(e)}"), 500

# ---------------------- 3.7 管理员全局阈值配置接口 ----------------------
@app.route("/admin/threshold", methods=["GET"])
@admin_required
def get_admin_threshold():
    """管理员获取全局阈值配置"""
    try:
        conn, cursor = get_db_conn()
        # 查询启用的全局阈值配置
        cursor.execute("""
            SELECT 
                name, 
                min_value, 
                max_value, 
                update_time 
            FROM tb_global_threshold_config 
            WHERE status = 'enable'
        """)
        global_configs = cursor.fetchall()
        conn.close()

        # 转换为前端需要的格式
        threshold_data = {
            "heartRateMin": next((c["min_value"] for c in global_configs if c["name"] == "心率"), 60),
            "heartRateMax": next((c["max_value"] for c in global_configs if c["name"] == "心率"), 100),
            "oxygenMin": next((c["min_value"] for c in global_configs if c["name"] == "血氧"), 90),
            "oxygenMax": next((c["max_value"] for c in global_configs if c["name"] == "血氧"), 100),
            "systolicMin": next((c["min_value"] for c in global_configs if c["name"] == "收缩压"), 90),
            "systolicMax": next((c["max_value"] for c in global_configs if c["name"] == "收缩压"), 140),
            "diastolicMin": next((c["min_value"] for c in global_configs if c["name"] == "舒张压"), 60),
            "diastolicMax": next((c["max_value"] for c in global_configs if c["name"] == "舒张压"), 90),
            "tempMin": next((c["min_value"] for c in global_configs if c["name"] == "体温"), 36.0),
            "tempMax": next((c["max_value"] for c in global_configs if c["name"] == "体温"), 37.5)
        }

        return make_response(
            "success",
            200,
            "获取全局阈值配置成功",
            threshold_data
        )

    except Exception as e:
        return make_response("error", 500, f"获取全局阈值失败：{str(e)}"), 500

@app.route("/admin/save-threshold", methods=["POST"])
@admin_required
def save_admin_threshold():
    try:
        req_data = request.json
        # 省略参数校验...

        conn, cursor = get_db_conn()
        try:
            # 定义需要更新的阈值项，体温直接用前端传来的值
            threshold_items = [
                ("心率", req_data["heart_rate_min"], req_data["heart_rate_max"]),
                ("血氧", req_data["oxygen_min"], 100),
                ("收缩压", req_data["systolic_min"], req_data["systolic_max"]),
                ("舒张压", req_data["diastolic_min"], req_data["diastolic_max"]),
                # 体温直接存真实值，不再×10
                ("体温", req_data["temp_min"], req_data["temp_max"])
            ]

            update_sql = """
            UPDATE tb_global_threshold_config 
            SET min_value = %s, max_value = %s, update_time = NOW()
            WHERE name = %s AND status = 'enable'
            """
            for name, min_val, max_val in threshold_items:
                cursor.execute(update_sql, (min_val, max_val, name))
                if cursor.rowcount == 0:
                    insert_sql = """
                    INSERT INTO tb_global_threshold_config (
                        name, min_value, max_value, status, update_time
                    ) VALUES (%s, %s, %s, 'enable', NOW())
                    """
                    cursor.execute(insert_sql, (name, min_val, max_val))

            conn.commit()
            conn.close()
            return make_response("success", 200, "全局阈值配置保存成功")
        except Exception as e:
            conn.rollback()
            conn.close()
            raise e
    except Exception as e:
        return make_response("error", 500, f"保存失败：{str(e)}")


@app.route("/sleep/submit-record", methods=["POST"])
@login_required
def sleep_submit_record():
    """用户睡醒后提交单次完整睡眠记录，存入sleep_record表"""
    try:
        user_id = g.user_id
        req_data = request.json

        # 接收前端睡眠字段（直接接收小时数）
        sleep_start_time = req_data.get("sleep_start_time")
        sleep_end_time = req_data.get("sleep_end_time")
        deep_sleep_hour = req_data.get("deep_sleep_hour")  # 直接是小时
        light_sleep_hour = req_data.get("light_sleep_hour")  # 直接是小时
        sleep_score = req_data.get("sleep_score")

        # 1. 非空参数校验（修正变量名错误）
        check_list = [sleep_start_time, sleep_end_time, deep_sleep_hour, light_sleep_hour, sleep_score]
        if None in check_list:
            return make_response("error", 400, "睡眠参数不全，入睡时间、睡醒时间、深睡时长、浅睡时长、睡眠评分不能为空"), 400

        # 3. 类型与数值范围校验（直接处理小时数）
        try:
            deep_sleep_hour = float(deep_sleep_hour)
            light_sleep_hour = float(light_sleep_hour)
            sleep_score = int(sleep_score)

            # 时长不能负数
            if deep_sleep_hour < 0 or light_sleep_hour < 0:
                return make_response("error", 400, "深睡/浅睡时长不能为负数"), 400
            # 评分 0~100
            if not (0 <= sleep_score <= 100):
                return make_response("error", 400, "睡眠评分范围必须是0~100"), 400
        except (ValueError, TypeError):
            return make_response("error", 400, "深睡、浅睡时长需为数字，睡眠评分必须为整数"), 400

        # 4. 数据库连接
        conn, cursor = get_db_conn()
        try:
            # 插入睡眠记录SQL，匹配sleep_record表结构
            insert_sql = """
            INSERT INTO sleep_record(
                user_id, sleep_start_time, sleep_end_time,
                deep_sleep_hour, light_sleep_hour, sleep_score, create_time
            ) VALUES (%s, %s, %s, %s, %s, %s, NOW())
            """
            cursor.execute(insert_sql, (
                user_id,
                sleep_start_time,
                sleep_end_time,
                deep_sleep_hour,
                light_sleep_hour,
                sleep_score
            ))
            conn.commit()
            return make_response("success", 200, "睡眠记录保存成功")

        finally:
            conn.close()

    except Exception as e:
        # 异常回滚关闭连接
        try:
            if 'conn' in locals() and conn.open:
                conn.rollback()
                conn.close()
        except:
            pass
        return make_response("error", 500, f"睡眠记录存储失败：{str(e)}"), 500


@app.route("/sleep/get-record-list", methods=["GET"])
@login_required
def sleep_get_record_list():
    """分页获取用户睡眠完整记录，仿照健康数据分页格式"""
    try:
        user_id = g.user_id
        # 获取分页参数，默认第1页、每页10条
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 10))
        offset = (page - 1) * page_size

        conn, cursor = get_db_conn()

        # 分页查询当前用户睡眠记录，按创建时间倒序
        data_sql = """
        SELECT 
            id,
            sleep_start_time,
            sleep_end_time,
            deep_sleep_hour,
            light_sleep_hour,
            sleep_score,
            create_time
        FROM sleep_record
        WHERE user_id = %s
        ORDER BY create_time DESC
        LIMIT %s, %s
        """
        cursor.execute(data_sql, (user_id, offset, page_size))
        record_list = cursor.fetchall()

        # 查询当前用户睡眠记录总条数
        count_sql = "SELECT COUNT(*) AS total FROM sleep_record WHERE user_id = %s"
        cursor.execute(count_sql, (user_id,))
        total = cursor.fetchone()["total"]
        total_pages = (total + page_size - 1) // page_size

        # 数据格式化：时间、总睡眠时长、睡眠质量（和管理员端睡眠数据逻辑统一）
        for item in record_list:
            # 1. 时间格式化
            if item.get("sleep_start_time"):
                item["sleep_start_time"] = item["sleep_start_time"].strftime("%Y-%m-%d %H:%M:%S")
            if item.get("sleep_end_time"):
                item["sleep_end_time"] = item["sleep_end_time"].strftime("%Y-%m-%d %H:%M:%S")
            if item.get("create_time"):
                item["create_time"] = item["create_time"].strftime("%Y-%m-%d %H:%M:%S")

            # 2. 计算总睡眠时长（深睡 + 浅睡，保留1位小数）
            total_sleep = float(item["deep_sleep_hour"]) + float(item["light_sleep_hour"])
            item["sleep_duration"] = round(total_sleep, 1)

            # 3. 根据睡眠评分匹配睡眠质量文字
            score = int(item["sleep_score"])
            if score >= 90:
                item["sleep_quality"] = "优秀"
            elif score >= 70:
                item["sleep_quality"] = "良好"
            elif score >= 50:
                item["sleep_quality"] = "一般"
            else:
                item["sleep_quality"] = "较差"

        conn.close()

        # 统一返回格式（和健康数据、用户列表接口结构一致）
        return make_response(
            "success",
            200,
            "查询睡眠记录成功",
            {
                "list": record_list,
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages
            }
        )

    except Exception as e:
        # 异常处理：关闭数据库连接
        if 'conn' in locals():
            conn.close()
        return make_response("error", 500, f"查询睡眠记录失败：{str(e)}"), 500
    
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=BACKEND_PORT, debug=True)