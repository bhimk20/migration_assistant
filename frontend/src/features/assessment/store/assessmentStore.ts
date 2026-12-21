import { create } from "zustand";

import type { AssessmentSection } from "../types";

const TOKEN_KEY = "amip_token";
const PROG_KEY = "amip_program";
const ROLE_KEY = "amip_demo_role";

function safeGetItem(key: string): string | null {
  try {
    if (typeof localStorage !== "undefined" && typeof localStorage.getItem === "function") {
      return localStorage.getItem(key);
    }
  } catch {
    // Ignore storage access errors in restricted/headless environments
  }
  return null;
}

function safeSetItem(key: string, value: string): void {
  try {
    if (typeof localStorage !== "undefined" && typeof localStorage.setItem === "function") {
      localStorage.setItem(key, value);
    }
  } catch {
    // Ignore storage access errors
  }
}

function safeRemoveItem(key: string): void {
  try {
    if (typeof localStorage !== "undefined" && typeof localStorage.removeItem === "function") {
      localStorage.removeItem(key);
    }
  } catch {
    // Ignore storage access errors
  }
}

interface AssessmentStoreState {
  activeSection: AssessmentSection;
  selectedProgramId: string;
  selectedAppId: string;
  selectedRunId: string;
  token: string | null;
  demoRole: string;
  toast: { message: string; tone: "success" | "error" | "info" } | null;

  setActiveSection: (section: AssessmentSection) => void;
  openAppDetail: (appId: string) => void;
  openAssessmentDetail: (runId: string) => void;
  setSelectedProgramId: (programId: string) => void;
  setSelectedAppId: (appId: string) => void;
  setToken: (token: string | null) => void;
  setDemoRole: (role: string) => void;
  notify: (message: string, tone?: "success" | "error" | "info") => void;
  clearToast: () => void;
}

export const useAssessmentStore = create<AssessmentStoreState>((set) => ({
  activeSection: "dashboard",
  selectedProgramId: safeGetItem(PROG_KEY) || "",
  selectedAppId: "",
  selectedRunId: "",
  token: safeGetItem(TOKEN_KEY),
  demoRole: safeGetItem(ROLE_KEY) || "platform_admin",
  toast: null,

  setActiveSection: (activeSection) => set({ activeSection }),

  openAppDetail: (appId) =>
    set({ selectedAppId: appId, activeSection: "app-detail" }),

  openAssessmentDetail: (runId) =>
    set({ selectedRunId: runId, activeSection: "assessment-detail" }),

  setSelectedProgramId: (programId) => {
    safeSetItem(PROG_KEY, programId);
    set({ selectedProgramId: programId });
  },

  setSelectedAppId: (selectedAppId) => set({ selectedAppId }),

  setToken: (token) => {
    if (token) safeSetItem(TOKEN_KEY, token);
    else safeRemoveItem(TOKEN_KEY);
    set({ token });
  },

  setDemoRole: (demoRole) => {
    safeSetItem(ROLE_KEY, demoRole);
    set({ demoRole });
  },

  notify: (message, tone = "success") => {
    set({ toast: { message, tone } });
  },

  clearToast: () => set({ toast: null }),
}));

