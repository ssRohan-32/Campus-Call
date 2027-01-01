import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  const refreshUnread = useCallback(async () => {
    try {
      const data = await api.get('/users/notifications/unread-count');
      setUnreadNotifications(data.unread_count || 0);
    } catch {
      setUnreadNotifications(0);
    }
  }, []);

  const refreshMe = useCallback(async () => {
    try {
      const data = await api.get('/auth/me');
      setUser(data.user);
      refreshUnread();
      return data.user;
    } catch {
      setUser(null);
      setUnreadNotifications(0);
      return null;
    } finally {
      setLoading(false);
    }
  }, [refreshUnread]);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const login = async (email, password) => {
    const data = await api.post('/auth/login', { email, password });
    if (data.requires_2fa) {
      return { requires_2fa: true, challenge_id: data.challenge_id, message: data.message };
    }
    if (data.requires_2fa_enrollment) {
      return {
        requires_2fa_enrollment: true,
        challenge_id: data.challenge_id,
        secret_manual_entry: data.secret_manual_entry,
        qr_code_data_uri: data.qr_code_data_uri,
        message: data.message,
      };
    }
    throw new Error('Server refused to issue session without two-factor verification.');
  };

  const verify2faLogin = async (challengeId, { otpCode, recoveryCode }) => {
    const data = await api.post('/auth/login/verify-2fa', {
      challenge_id: challengeId,
      ...(otpCode ? { otp_code: otpCode } : {}),
      ...(recoveryCode ? { recovery_code: recoveryCode } : {}),
    });
    setUser(data.user);
    refreshUnread();
    return data.user;
  };

  const verify2faEnrollment = async (challengeId, otpCode) => {
    const data = await api.post('/auth/2fa/verify-enrollment', {
      challenge_id: challengeId,
      otp_code: otpCode,
    });
    setUser(data.user);
    refreshUnread();
    return data;
  };

  const register = async (payload) => {
    // Backend returns an enroll_2fa challenge with ZERO session cookies until OTP passes!
    return api.post('/auth/register', payload);
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // ignore
    }
    setUser(null);
    setUnreadNotifications(0);
  };

  const logoutAll = async () => {
    await api.post('/auth/logout-all');
    setUser(null);
    setUnreadNotifications(0);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        unreadNotifications,
        setUnreadNotifications,
        refreshUnread,
        refreshMe,
        login,
        verify2faLogin,
        verify2faEnrollment,
        register,
        logout,
        logoutAll,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
