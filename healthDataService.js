/**
 * 健康数据服务模块 - 负责数据生成、上传、格式校验
 * 可独立维护、测试，便于后续扩展
 */
class HealthDataService {
  constructor(baseUrl, token) {
    this.baseUrl = baseUrl || 'http://127.0.0.1:5001';
    this.token = token;
    this.headers = {
      'Authorization': `Bearer ${this.token}`,
      'Content-Type': 'application/json'
    };
  }

  /**
   * 获取请求头（统一封装）
   */
  getHeaders() {
    return this.headers;
  }

  /**
   * 生成模拟健康数据（可扩展为真实设备数据解析）
   * @returns {Object} 标准化健康数据
   */
  generateMockHealthData() {
    return {
      heart_rate: Math.floor(Math.random() * 25) + 65, // 心率 65-90
      oxygen: Math.floor(Math.random() * 4) + 95, // 血氧 95-99
      systolic: Math.floor(Math.random() * 20) + 110, // 收缩压 110-130
      diastolic: Math.floor(Math.random() * 10) + 70, // 舒张压 70-80
      temp: (Math.random() * 0.8 + 36.0).toFixed(1) * 1, // 体温 36.0-36.8
      create_time: new Date().toLocaleString('zh-CN') // 数据生成时间
    };
  }

  /**
   * 校验健康数据格式（防止非法数据上传）
   * @param {Object} data 待校验数据
   * @returns {Boolean} 校验结果
   */
  validateHealthData(data) {
    const requiredFields = ['heart_rate', 'oxygen', 'systolic', 'diastolic', 'temp'];
    // 检查必填字段
    for (const field of requiredFields) {
      if (data[field] === undefined || data[field] === null) {
        console.error(`数据校验失败：缺少字段 ${field}`);
        return false;
      }
    }
    // 数值范围基础校验
    if (data.heart_rate < 0 || data.heart_rate > 200) {
      console.error('心率数值超出合理范围');
      return false;
    }
    if (data.oxygen < 0 || data.oxygen > 100) {
      console.error('血氧数值超出合理范围');
      return false;
    }
    if (data.systolic < 0 || data.systolic > 300 || data.diastolic < 0 || data.diastolic > 200) {
      console.error('血压数值超出合理范围');
      return false;
    }
    if (data.temp < 30 || data.temp > 45) {
      console.error('体温数值超出合理范围');
      return false;
    }
    return true;
  }

  /**
   * 上传健康数据到后端
   * @param {Object} data 待上传数据（可选，不传则自动生成）
   * @returns {Promise<Object>} 上传结果
   */
  async uploadHealthData(data = null) {
    try {
      // 若无传入数据，自动生成模拟数据
      const uploadData = data || this.generateMockHealthData();
      
      // 数据校验
      if (!this.validateHealthData(uploadData)) {
        return { status: 'error', message: '数据格式校验失败' };
      }

      // 调用后端接口上传
      const response = await axios.post(
        `${this.baseUrl}/upload-health-data`,
        uploadData,
        { headers: this.getHeaders() }
      );

      const resData = response.data;
      if (resData.status === 'success') {
        console.log('数据上传成功：', uploadData);
        return { status: 'success', data: uploadData };
      } else {
        console.error('数据上传失败（后端返回错误）：', resData.message);
        return { status: 'error', message: resData.message };
      }
    } catch (error) {
      console.error('数据上传请求异常：', error);
      const errorMsg = error.response?.data?.message || '网络异常，上传失败';
      return { status: 'error', message: errorMsg };
    }
  }

  /**
   * 获取最新健康数据
   * @returns {Promise<Object>} 最新数据
   */
  async getLatestHealthData() {
    try {
      const response = await axios.get(
        `${this.baseUrl}/latest-health-data`,
        { headers: this.getHeaders() }
      );
      const resData = response.data;
      if (resData.status === 'success' && resData.data) {
        return { status: 'success', data: resData.data };
      } else {
        return { status: 'error', message: resData.message || '获取最新数据失败' };
      }
    } catch (error) {
      console.error('获取最新数据异常：', error);
      const errorMsg = error.response?.data?.message || '网络异常，获取失败';
      return { status: 'error', message: errorMsg };
    }
  }

  /**
   * 批量上传历史健康数据（扩展方法）
   * @param {Array} dataList 数据列表
   * @returns {Promise<Object>} 批量上传结果
   */
  async batchUploadHealthData(dataList) {
    try {
      // 批量校验
      const validList = dataList.filter(item => this.validateHealthData(item));
      if (validList.length !== dataList.length) {
        console.warn(`批量上传：${dataList.length - validList.length} 条数据校验失败，已过滤`);
      }

      const response = await axios.post(
        `${this.baseUrl}/batch-upload-health-data`,
        { list: validList },
        { headers: this.getHeaders() }
      );

      const resData = response.data;
      if (resData.status === 'success') {
        return { status: 'success', uploaded: validList.length, data: validList };
      } else {
        return { status: 'error', message: resData.message };
      }
    } catch (error) {
      console.error('批量上传异常：', error);
      const errorMsg = error.response?.data?.message || '批量上传失败';
      return { status: 'error', message: errorMsg };
    }
  }
}

// 暴露服务类（支持浏览器/模块化环境）
if (typeof window !== 'undefined') {
  window.HealthDataService = HealthDataService;
}
if (typeof module !== 'undefined' && module.exports) {
  module.exports = HealthDataService;
}