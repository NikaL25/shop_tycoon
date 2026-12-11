import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, clearCsrfToken, setUnauthorizedHandler } from '../../services/api'
import type { User } from '../../types/api'

interface AuthContextValue {
  user: User | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (email: string, password: string) => Promise<User>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  const clearClientSession = useCallback(() => {
    clearCsrfToken()
    setUser(null)
    queryClient.clear()
  }, [queryClient])

  useEffect(() => {
    setUnauthorizedHandler(clearClientSession)
    return () => setUnauthorizedHandler(null)
  }, [clearClientSession])

  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const me = await api.authMe()
        if (active) {
          setUser(me)
        }
      } catch {
        if (active) {
          setUser(null)
        }
      } finally {
        if (active) {
          setIsLoading(false)
        }
      }
    })()
    return () => {
      active = false
    }
  }, [])

  const login = useCallback(
    async (email: string, password: string): Promise<User> => {
      const res = await api.authLogin({ email, password })
      // Wipe any stale data from a previously signed-in account before loading the new session
      queryClient.clear()
      setUser(res.user)
      return res.user
    },
    [queryClient]
  )

  const register = useCallback(
    async (email: string, password: string): Promise<User> => {
      const res = await api.authRegister({ email, password })
      queryClient.clear()
      setUser(res.user)
      return res.user
    },
    [queryClient]
  )

  const logout = useCallback(async () => {
    try {
      await api.authLogout()
    } catch {
      // Clear local state even if session was already expired
    } finally {
      clearClientSession()
    }
  }, [clearClientSession])

  return (
    <AuthContext.Provider value={{ user, isLoading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside <AuthProvider>.')
  }
  return ctx
}
