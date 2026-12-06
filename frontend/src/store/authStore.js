import { create } from "zustand";
import { persist } from "zustand/middleware";

/**
 * Normalise the MongoDB user doc so the frontend always uses `user.id`
 * regardless of whether the backend sends `_id` or `id`.
 */
function normaliseUser(user) {
  if (!user) return null;
  return {
    ...user,
    id: user.id || user._id || null,
  };
}

export const useAuthStore = create(
  persist(
    (set, get) => ({
      token: null,
      refreshToken: null,
      user: null,

      setTokens: (accessToken, refreshToken) =>
        set({ token: accessToken, refreshToken }),

      setUser: (user) => set({ user: normaliseUser(user) }),

      login: (tokens, user) =>
        set({
          token: tokens.access_token,
          refreshToken: tokens.refresh_token,
          user: normaliseUser(user),
        }),

      logout: () => set({ token: null, refreshToken: null, user: null }),

      isAuthenticated: () => !!get().token,

      hasRole: (...roles) => {
        const role = get().user?.role;
        return role ? roles.includes(role) : false;
      },
    }),
    {
      name: "land-records-auth",
      partialize: (state) => ({
        token: state.token,
        refreshToken: state.refreshToken,
        user: state.user,
      }),
    }
  )
);
