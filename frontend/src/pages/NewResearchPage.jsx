import React, { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ArrowRight, Layers, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { ErrorBanner } from "@/components/common/ErrorBanner";
import { useApp } from "@/context/AppContext";
import { useToastNotification } from "@/context/ToastContext";
import { EXAMPLE_RESEARCH_PROMPTS, RESEARCH_DEPTH_OPTIONS } from "@/constants/research";
import { startResearchSession } from "@/services/researchService";
import { cn } from "@/utils/cn";

const newResearchSchema = z.object({
  title: z
    .string()
    .max(300, "Title cannot exceed 300 characters.")
    .optional(),
  research_query: z
    .string()
    .trim()
    .min(10, "Research query must be at least 10 characters so agents can decompose tasks.")
    .max(4000, "Research query cannot exceed 4,000 characters."),
  research_depth: z.enum(["quick", "standard", "comprehensive", "deep"]),
});

export function NewResearchPage() {
  const navigate = useNavigate();
  const { preferences, bumpWorkspaceVersion } = useApp();
  const { showSuccess, showError } = useToastNotification();
  const [submitError, setSubmitError] = useState(null);
  const submittingLockRef = useRef(false);

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(newResearchSchema),
    defaultValues: {
      title: "",
      research_query: "",
      research_depth: preferences.defaultDepth || "standard",
    },
  });

  const selectedDepth = watch("research_depth");

  const applyTemplate = (template) => {
    setValue("title", template.title, { shouldValidate: true });
    setValue("research_query", template.query, { shouldValidate: true });
    setValue("research_depth", template.depth, { shouldValidate: true });
  };

  const onSubmit = async (values) => {
    if (submittingLockRef.current) return;
    submittingLockRef.current = true;
    setSubmitError(null);

    try {
      const response = await startResearchSession(values);
      bumpWorkspaceVersion();
      showSuccess(
        "Research Session Queued",
        `Session created (${response.status}). Autonomous workflow execution has started.`
      );
      navigate(`/research/${response.session_id}`);
    } catch (err) {
      const msg = err.normalized?.message || "Failed to start research session.";
      setSubmitError(msg);
      showError("Could Not Start Research", msg);
    } finally {
      submittingLockRef.current = false;
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Launch Autonomous Research
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Submit a research objective to FastAPI. Session creation immediately dispatches the
          asynchronous LangGraph multi-agent pipeline and redirects you to track live execution.
        </p>
      </div>

      {submitError ? (
        <ErrorBanner title="Could not start research session" message={submitError} />
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Research Objective</CardTitle>
            <CardDescription>
              Sent directly to POST /api/v1/agent/research.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
              <div className="space-y-1.5">
                <label htmlFor="title" className="text-sm font-medium text-foreground">
                  Session Title <span className="text-xs text-muted-foreground">(optional)</span>
                </label>
                <Input
                  id="title"
                  placeholder="e.g., Frontier LLM Architectures & Reasoning Bottlenecks"
                  disabled={isSubmitting}
                  {...register("title")}
                />
                {errors.title ? (
                  <p className="text-xs text-rose-600">{errors.title.message}</p>
                ) : null}
              </div>

              <div className="space-y-1.5">
                <label htmlFor="research_query" className="text-sm font-medium text-foreground">
                  Research Query <span className="text-rose-500">*</span>
                </label>
                <Textarea
                  id="research_query"
                  rows={6}
                  disabled={isSubmitting}
                  placeholder="Describe what the agents should investigate, compare, verify, and synthesize..."
                  {...register("research_query")}
                />
                {errors.research_query ? (
                  <p className="text-xs text-rose-600">{errors.research_query.message}</p>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    10 to 4,000 characters. Be explicit about scope, comparisons, and verification goals.
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <span className="text-sm font-medium text-foreground">Research Depth</span>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {RESEARCH_DEPTH_OPTIONS.map((option) => {
                    const active = selectedDepth === option.value;
                    return (
                      <button
                        key={option.value}
                        type="button"
                        disabled={isSubmitting}
                        onClick={() =>
                          setValue("research_depth", option.value, { shouldValidate: true })
                        }
                        className={cn(
                          "flex flex-col items-start rounded-xl border p-3.5 text-left transition-all",
                          active
                            ? "border-primary bg-primary/5 ring-1 ring-primary/30"
                            : "border-border hover:bg-accent/50"
                        )}
                      >
                        <div className="flex w-full items-center justify-between">
                          <span className="text-sm font-semibold text-foreground">
                            {option.label}
                          </span>
                          <span className="text-[11px] text-muted-foreground">
                            ~{option.recommendedIterations} loop(s)
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-muted-foreground">{option.description}</p>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-col-reverse gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Layers className="h-3.5 w-3.5" />
                  Agents pause at Human Review before final completion.
                </p>
                <Button type="submit" size="lg" disabled={isSubmitting}>
                  {isSubmitting ? "Creating & Dispatching..." : "Start Research Session"}
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <Sparkles className="h-4 w-4 text-primary" />
              Example Prompts
            </CardTitle>
            <CardDescription>Click any template to populate the brief.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {EXAMPLE_RESEARCH_PROMPTS.map((template) => (
              <button
                key={template.title}
                type="button"
                disabled={isSubmitting}
                onClick={() => applyTemplate(template)}
                className="w-full rounded-xl border border-border bg-background/70 p-3 text-left transition-colors hover:border-primary/40 hover:bg-accent/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-semibold text-foreground">{template.title}</p>
                  <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] uppercase text-muted-foreground">
                    {template.depth}
                  </span>
                </div>
                <p className="mt-1.5 line-clamp-3 text-xs text-muted-foreground">
                  {template.query}
                </p>
              </button>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
