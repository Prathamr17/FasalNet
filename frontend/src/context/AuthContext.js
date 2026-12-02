// context/AuthContext.js — v5: Google OAuth + standard auth
import { createContext, useContext, useState, useEffect, useCallback } from "react";
import { authAPI } from "../services/api";
import i18n, { normalizeLang } from "../i18n";

const AuthContext = createContext(null);

function syncLanguageFromUserIfUnset(userData) {
  if (!localStorage.getItem("fasalnet_lang") && userData?.language) {
    i18n.changeLanguage(normalizeLang(userData.language));
  }
}

export function AuthProvider({ children }) {
  const [user,    setUser]    = useState(null);
  const [loading, setLoading] = useState(true);

  // Re-hydrate from localStorage and verify active token when present
  useEffect(() => {
    let active = true;
    const token = localStorage.getItem("fasalnet_token");
    const saved = localStorage.getItem("fasalnet_user");
    if (token && saved) {
      try {
        setUser(JSON.parse(saved));
      } catch {
        localStorage.removeItem("fasalnet_user");
      }
      authAPI.me()
        .then(({ data }) => {
          if (!active) return;
          if (data?.user) {
            setUser(data.user);
            localStorage.setItem("fasalnet_user", JSON.stringify(data.user));
          }
        })
        .catch((err) => {
          if (!active) return;
          if (err?.response?.status === 401) {
            localStorage.removeItem("fasalnet_token");
            localStorage.removeItem("fasalnet_user");
            setUser(null);
          }
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else {
      setLoading(false);
    }
    return () => { active = false; };
  }, []);

  // ── Set session directly (e.g. after OTP signup) ───────────────
  const setSession = useCallback((token, userData) => {
    if (token) localStorage.setItem("fasalnet_token", token);
    if (userData) {
      localStorage.setItem("fasalnet_user", JSON.stringify(userData));
      setUser(userData);
      syncLanguageFromUserIfUnset(userData);
    }
  }, []);

  // ── Standard login ─────────────────────────────────────────────
  const login = useCallback(async (phone, password) => {
    const { data } = await authAPI.login({ phone: (phone || "").trim(), password });
    localStorage.setItem("fasalnet_token", data.token);
    localStorage.setItem("fasalnet_user",  JSON.stringify(data.user));
    setUser(data.user);
    syncLanguageFromUserIfUnset(data.user);
    return data.user;
  }, []);

  // ── Standard signup ────────────────────────────────────────────
  const signup = useCallback(async (payload) => {
    const { data } = await authAPI.signup(payload);
    localStorage.setItem("fasalnet_token", data.token);
    localStorage.setItem("fasalnet_user",  JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  }, []);

  // ── Google OAuth login ─────────────────────────────────────────
  // Call this with the Google ID-token string returned by the Google
  // Sign-In SDK (google.accounts.id.initialize callback).
  const loginWithGoogle = useCallback(async (idToken, role = "farmer") => {
    const { data } = await authAPI.googleLogin({ id_token: idToken, role });
    localStorage.setItem("fasalnet_token", data.token);
    localStorage.setItem("fasalnet_user",  JSON.stringify(data.user));
    setUser(data.user);
    syncLanguageFromUserIfUnset(data.user);
    return data.user;
  }, []);

  // ── Update cached user (after profile/settings change) ─────────
  const refreshUser = useCallback((updatedUser) => {
    setUser(updatedUser);
    localStorage.setItem("fasalnet_user", JSON.stringify(updatedUser));
  }, []);

  // ── Logout ──────────────────────────────────────────────────────
  const logout = useCallback(() => {
    localStorage.removeItem("fasalnet_token");
    localStorage.removeItem("fasalnet_user");
    // Revoke Google session if present
    if (window.google?.accounts?.id) {
      try { window.google.accounts.id.disableAutoSelect(); } catch { /* ok */ }
    }
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, loginWithGoogle, logout, refreshUser, setSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
