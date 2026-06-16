// config.js - 全局配置文件，所有页面引入此文件即可
// window.AppConfig = {
//   serverIp: '10.87.37.185', //统一修改这里，确保simulate.py\app.py和config.js一致
//   serverPort: '5000',
//   // 可扩展其他配置：如模拟数据服务地址、超时时间等
//   mockServerPort: '5001'
// }
// config.js - 全局配置文件，所有页面引入此文件即可
window.AppConfig = {
  // 自动获取当前页面的主机IP/域名（去掉协议、端口，仅保留IP/域名）
  get serverIp() {
    // 提取当前页面的主机地址（例：https://10.87.37.185:8080/index.html → 10.87.37.185）
    return window.location.hostname;
  },
  // 若需自动获取端口，也可复用此逻辑
  serverPort: '5000', 
  mockServerPort: '5001',
  
  // 扩展：拼接完整接口地址（可选，方便调用）
  get baseApiUrl() {
    return `http://${this.serverIp}:${this.serverPort}`;
  }
};