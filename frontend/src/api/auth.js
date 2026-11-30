import client from "./client";

export const login = (email, password) =>
  client.post("/auth/login/", { email, password });

export const register = (data) => client.post("/auth/register/", data);

export const logout = (refreshToken) =>
  client.post("/auth/logout/", { refresh_token: refreshToken });

export const getMe = () => client.get("/auth/me/");

export const updateProfile = (data) => client.patch("/auth/me/", data);

export const changePassword = (oldPassword, newPassword) =>
  client.post("/auth/me/change-password/", {
    old_password: oldPassword,
    new_password: newPassword,
  });
