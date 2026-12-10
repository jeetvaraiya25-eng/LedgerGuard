import { Bot, Scale, ScanSearch, ShieldCheck, UserRound } from "lucide-react"

const steps = [
  {
    title: "Deterministic matching",
    kind: "Rules",
    icon: ShieldCheck,
    accent: "border-t-[#059669]",
    body: "Bank, ledger, and invoice rows are compared before any model is called. An exact match can be authorized here.",
  },
  {
    title: "AI investigation",
    kind: "Model",
    icon: Bot,
    accent: "border-t-primary",
    body: "An investigator may propose a link. The proposal has to cite source records. A proposal is not an allocation.",
  },
  {
    title: "AI verification",
    kind: "Separate model",
    icon: ScanSearch,
    accent: "border-t-primary",
    body: "A second call checks the proposal. It does not treat the investigator's explanation as proof.",
  },
  {
    title: "Integrity authorization",
    kind: "Deterministic",
    icon: Scale,
    accent: "border-t-[#059669]",
    body: "The gate recomputes integer cents. Agreement between the two models cannot override it.",
  },
  {
    title: "Human review",
    kind: "Person",
    icon: UserRound,
    accent: "border-t-[#D97706]",
    body: "What the rules and the gate leave open waits for a person. That decision is not a payment.",
  },
]

export function Workflow() {
  return (
    <ol className="grid gap-3 lg:grid-cols-5">
      {steps.map((step, index) => (
        <li key={step.title} className={`relative rounded-md border border-border border-t-2 bg-card p-4 shadow-sm ${step.accent}`}>
          {index < steps.length - 1 ? (
            <span className="absolute top-9 left-[3.25rem] hidden h-px w-[calc(100%-1.25rem)] bg-border lg:block" aria-hidden="true" />
          ) : null}
          <div className="relative z-10 flex items-center justify-between">
            <span className="flex size-8 items-center justify-center rounded-md border border-border bg-card text-primary">
              <step.icon className="size-4" aria-hidden="true" />
            </span>
            <span className="num text-xs font-medium text-muted-foreground">0{index + 1}</span>
          </div>
          <p className="mt-3 text-xs font-semibold tracking-wide text-primary uppercase">{step.kind}</p>
          <h3 className="mt-1 text-base font-semibold leading-snug">{step.title}</h3>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">{step.body}</p>
        </li>
      ))}
    </ol>
  )
}
