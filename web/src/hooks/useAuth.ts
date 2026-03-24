import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { useAuthStore } from "../stores/auth";
import { login, type LoginRequest } from "../services/server";

export function useLogin() {
  const setAuth = useAuthStore((s) => s.setAuth);
  const navigate = useNavigate();

  return useMutation({
    mutationFn: (data: LoginRequest) => login(data),
    onSuccess: (response) => {
      setAuth(response.access_token, {
        id: response.user.id,
        username: response.user.username,
        email: response.user.email,
        role: response.user.role as "admin" | "user",
      });
      navigate("/");
    },
  });
}

export function useLogout() {
  const logout = useAuthStore((s) => s.logout);
  const navigate = useNavigate();

  return useCallback(() => {
    logout();
    navigate("/login");
  }, [logout, navigate]);
}
