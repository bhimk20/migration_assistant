import { useAssessmentContext, useAssessmentFetch } from "../hooks/useAssessmentContext";
import type { AssessmentApplication } from "../types";
import { NativeSelect } from "./common";

export function AppPicker({
  value,
  onChange,
  testId = "app-picker",
  allowNone,
}: {
  value: string;
  onChange: (id: string) => void;
  testId?: string;
  allowNone?: boolean;
}) {
  const { programId } = useAssessmentContext();
  const { data } = useAssessmentFetch<AssessmentApplication[]>(
    programId ? "/applications" : null,
    { program_id: programId },
  );
  return (
    <NativeSelect
      testId={testId}
      value={value}
      onChange={onChange}
      className="min-w-[260px]"
      placeholder={allowNone ? "Program-level (no application)" : "Select application"}
      options={(data ?? []).map((a) => ({ value: a.id, label: `${a.app_code} · ${a.name}` }))}
    />
  );
}
