import { api } from "@/services";
import { store } from "@/store";
import type { AnalysisReport, DiagnosisAnswers } from "@/types";

// A reload cannot safely replay a POST. Only a confirmed quiz can arm a run.
let confirmed: DiagnosisAnswers | undefined;
let pending: Promise<AnalysisReport> | undefined;
export function confirmQuiz(answers: DiagnosisAnswers) {
  if (pending) return false;
  confirmed = { ...answers };
  return true;
}
export function takeConfirmation() {
  const answers = confirmed;
  confirmed = undefined;
  return answers;
}
export function submit(answers: DiagnosisAnswers) {
  if (pending) return pending;
  const photo = store.photo;
  pending = api
    .submitAnalysis({
      answers,
      hasPhoto: !!photo,
      photoQuality: photo?.quality ?? "questionnaire_only",
    })
    .finally(() => {
      pending = undefined;
    });
  return pending;
}
