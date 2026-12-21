import { useCallback, useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import { assessmentGet, fetchMe, fetchMeta, fetchPrograms } from "../api";
import { useAssessmentStore } from "../store/assessmentStore";
import type { AssessmentMeta, AssessmentUser, MigrationProgram } from "../types";

export function useAssessmentContext() {
  const queryClient = useQueryClient();
  const selectedProgramId = useAssessmentStore((s) => s.selectedProgramId);
  const setSelectedProgramId = useAssessmentStore((s) => s.setSelectedProgramId);
  const token = useAssessmentStore((s) => s.token);
  const demoRole = useAssessmentStore((s) => s.demoRole);
  const setToken = useAssessmentStore((s) => s.setToken);
  const setDemoRole = useAssessmentStore((s) => s.setDemoRole);
  const notify = useAssessmentStore((s) => s.notify);
  const openAppDetail = useAssessmentStore((s) => s.openAppDetail);
  const openAssessmentDetail = useAssessmentStore((s) => s.openAssessmentDetail);
  const setActiveSection = useAssessmentStore((s) => s.setActiveSection);

  const meQuery = useQuery<AssessmentUser>({
    queryKey: ["assessment", "me", token, demoRole],
    queryFn: fetchMe,
    retry: false,
  });

  const programsQuery = useQuery<MigrationProgram[]>({
    queryKey: ["assessment", "programs", token, demoRole],
    queryFn: fetchPrograms,
    enabled: Boolean(meQuery.data),
  });

  const metaQuery = useQuery<AssessmentMeta>({
    queryKey: ["assessment", "meta", token, demoRole],
    queryFn: fetchMeta,
    enabled: Boolean(meQuery.data),
  });

  const programs = programsQuery.data ?? [];
  const programId =
    programs.some((p) => p.id === selectedProgramId)
      ? selectedProgramId
      : (programs[0]?.id ?? "");

  useEffect(() => {
    if (programId && programId !== selectedProgramId) {
      setSelectedProgramId(programId);
    }
  }, [programId, selectedProgramId, setSelectedProgramId]);

  const user = meQuery.data ?? null;
  const can = useCallback(
    (perm: string) => Boolean(user?.permissions?.includes(perm)),
    [user],
  );

  const refreshPrograms = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ["assessment", "programs"] });
  }, [queryClient]);

  const logout = useCallback(() => {
    setToken(null);
    void queryClient.invalidateQueries({ queryKey: ["assessment"] });
  }, [setToken, queryClient]);

  return {
    user,
    userLoading: meQuery.isLoading,
    userError: meQuery.error,
    can,
    programs,
    programId,
    setProgramId: setSelectedProgramId,
    refreshPrograms,
    meta: metaQuery.data,
    demoRole,
    setDemoRole: (role: string) => {
      setDemoRole(role);
      void queryClient.invalidateQueries({ queryKey: ["assessment"] });
    },
    logout,
    notify,
    openAppDetail,
    openAssessmentDetail,
    setActiveSection,
  };
}

export function useAssessmentFetch<T>(
  path: string | null,
  params?: Record<string, string | number | boolean | undefined | null>,
) {
  const [tick, setTick] = useState(0);
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(Boolean(path));
  const [error, setError] = useState<string | null>(null);
  const demoRole = useAssessmentStore((s) => s.demoRole);
  const token = useAssessmentStore((s) => s.token);
  const key = JSON.stringify(params ?? {});

  useEffect(() => {
    if (!path) {
      setLoading(false);
      return;
    }
    let alive = true;
    setLoading(true);
    assessmentGet<T>(path, params)
      .then((res) => {
        if (alive) {
          setData(res);
          setError(null);
        }
      })
      .catch((err) => {
        if (alive) {
          setError(err instanceof Error ? err.message : "Request failed");
        }
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, tick, demoRole, token]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, loading, error, reload };
}
