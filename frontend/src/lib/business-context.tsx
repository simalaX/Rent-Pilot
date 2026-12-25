"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Business } from "./types";

const STORAGE_KEY = "veyro.activeBusinessId";

interface BusinessState {
  businesses: Business[];
  active: Business | null;
  loading: boolean;
  error: string | null;
  setActiveId: (id: string) => void;
  reload: () => Promise<void>;
}

const BusinessContext = createContext<BusinessState | null>(null);

export function BusinessProvider({ children }: { children: ReactNode }) {
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [activeId, setActiveIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api<Business[]>("/businesses?limit=100");
      setBusinesses(list);
      const stored = window.localStorage.getItem(STORAGE_KEY);
      const pick = list.find((b) => b.id === stored) ?? list[0] ?? null;
      setActiveIdState(pick ? pick.id : null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load businesses");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const setActiveId = (id: string) => {
    window.localStorage.setItem(STORAGE_KEY, id);
    setActiveIdState(id);
  };

  const active = businesses.find((b) => b.id === activeId) ?? null;

  return (
    <BusinessContext.Provider value={{ businesses, active, loading, error, setActiveId, reload }}>
      {children}
    </BusinessContext.Provider>
  );
}

export function useBusiness(): BusinessState {
  const ctx = useContext(BusinessContext);
  if (!ctx) throw new Error("useBusiness must be used inside BusinessProvider");
  return ctx;
}
