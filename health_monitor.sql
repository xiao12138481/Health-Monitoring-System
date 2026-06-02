-- 1. 创建数据库（指定UTF8编码，避免中文乱码）
CREATE DATABASE IF NOT EXISTS health_monitor 
DEFAULT CHARACTER SET utf8mb4 
DEFAULT COLLATE utf8mb4_unicode_ci;

-- 切换到刚创建的数据库
USE health_monitor;

-- 2. 用户表（单用户场景，创建默认管理员用户）
CREATE TABLE IF NOT EXISTS tb_user (
    id INT PRIMARY KEY AUTO_INCREMENT COMMENT '用户ID',
    username VARCHAR(50) NOT NULL UNIQUE DEFAULT 'admin' COMMENT '用户名',
    password VARCHAR(100) NOT NULL DEFAULT 'root123' COMMENT '密码',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) COMMENT '用户信息表';

-- 插入默认用户（用户名admin，密码root123）
INSERT INTO tb_user (username, password) VALUES ('admin', 'root123');

-- 3. 阈值配置表（存储前端设置的心率/血氧/血压/体温上下限）
CREATE TABLE IF NOT EXISTS tb_threshold (
    id INT PRIMARY KEY AUTO_INCREMENT COMMENT '配置ID',
    user_id INT NOT NULL DEFAULT 1 COMMENT '关联用户ID',
    heart_min INT DEFAULT 60 COMMENT '心率最小值',
    heart_max INT DEFAULT 100 COMMENT '心率最大值',
    oxygen_min INT DEFAULT 95 COMMENT '血氧最小值',
    oxygen_max INT DEFAULT 100 COMMENT '血氧最大值',
    systolic_min INT DEFAULT 90 COMMENT '收缩压最小值',
    systolic_max INT DEFAULT 140 COMMENT '收缩压最大值',
    diastolic_min INT DEFAULT 60 COMMENT '舒张压最小值',
    diastolic_max INT DEFAULT 90 COMMENT '舒张压最大值',
    temp_min DECIMAL(3,1) DEFAULT 36.0 COMMENT '体温最小值',
    temp_max DECIMAL(3,1) DEFAULT 37.3 COMMENT '体温最大值',
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    FOREIGN KEY (user_id) REFERENCES tb_user(id)
) COMMENT '健康指标阈值配置表';

-- 插入默认阈值（和你前端的初始配置一致）
INSERT INTO tb_threshold (user_id) VALUES (1);

-- 4. 健康数据表（核心，存储实时采集的健康数据）
CREATE TABLE IF NOT EXISTS tb_health_data (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '数据ID',
    user_id INT NOT NULL DEFAULT 1 COMMENT '关联用户ID',
    heart_rate INT NOT NULL COMMENT '心率（次/分）',
    oxygen INT NOT NULL COMMENT '血氧（%）',
    systolic INT NOT NULL COMMENT '收缩压（mmHg）',
    diastolic INT NOT NULL COMMENT '舒张压（mmHg）',
    temp DECIMAL(3,1) NOT NULL COMMENT '体温（℃）',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '采集时间',
    FOREIGN KEY (user_id) REFERENCES tb_user(id)
) COMMENT '健康实时数据记录表';

-- 插入3条测试数据，方便你后续验证
INSERT INTO tb_health_data (heart_rate, oxygen, systolic, diastolic, temp) 
VALUES 
(80, 98, 120, 80, 36.5),
(85, 97, 125, 82, 36.7),
(78, 99, 118, 79, 36.4);