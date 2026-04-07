import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  timeout: 30000,
});

// 请求拦截：自动附加 JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// 响应拦截：401 自动尝试刷新 token
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    // 登录接口的 401 是用户名/密码错误，不走 token 刷新逻辑
    const requestUrl: string = error.config?.url || "";
    const isLoginRequest = requestUrl.includes("/auth/login");
    if (error.response?.status === 401 && !error.config._retry && !isLoginRequest) {
      const refreshToken = localStorage.getItem("refresh_token");
      if (refreshToken) {
        error.config._retry = true;
        try {
          const res = await axios.post("/api/auth/refresh", {
            refresh_token: refreshToken,
          });
          localStorage.setItem("access_token", res.data.access_token);
          localStorage.setItem("refresh_token", res.data.refresh_token);
          error.config.headers.Authorization = `Bearer ${res.data.access_token}`;
          return api(error.config);
        } catch {
          localStorage.removeItem("access_token");
          localStorage.removeItem("refresh_token");
          localStorage.removeItem("user");
          window.location.href = "/admin/login";
        }
      } else {
        localStorage.removeItem("access_token");
        localStorage.removeItem("user");
        window.location.href = "/admin/login";
      }
    }
    return Promise.reject(error);
  },
);

export default api;
