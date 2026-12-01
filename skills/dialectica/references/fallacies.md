# Dialectica Engineering Decision Fallacies

Scan every user rationale during `FRAME` and `INTERROGATE` for these 8 recurring engineering fallacies. When spotted, name the fallacy neutrally (never mockingly), ask the Socratic counter-question, and record confirmed fallacies in `INTERROGATE.detected_fallacies`.

---

## 1. Hype-Driven Development

- **Detection Cue:** Choosing a tool because it is trending, recently launched, has high GitHub stars, or "everyone in AI/cloud is moving to it," without tying it to a concrete constraint.
- **Socratic Counter-Question:** "If this tool had been released 5 years ago with zero social media buzz, which specific technical bottleneck in your system would still require it?"
- **What to Verify:** Measurable gap that boring, battle-tested alternatives genuinely fail to satisfy.

## 2. Sunk Cost

- **Detection Cue:** Defending a weak architecture because "we already spent 3 weeks building the prototype," "we paid for the annual license," or "rewriting would waste prior effort."
- **Socratic Counter-Question:** "If you were starting this system from scratch today knowing what you know now, would you still choose this option—and how much *future* pain does keeping it create over the next 12 months?"
- **What to Verify:** Forward-looking total cost of ownership vs. realistic migration cost today.

## 3. Resume-Driven Architecture

- **Detection Cue:** Introducing Kubernetes, microservices, service meshes, event sourcing, or multi-agent orchestration for a problem a single binary or managed database solves cleanly.
- **Socratic Counter-Question:** "What exact failure mode happens if you ship the simplest boring version (single service / monolith / SQLite or Postgres) for the next 6 months?"
- **What to Verify:** Evidence that current team size and traffic actually justify the operational tax.

## 4. False Dichotomy

- **Detection Cue:** Framing the decision as only two extreme options ("build everything from scratch vs. total vendor lock-in" or "full rewrite vs. do nothing") while ignoring hybrid, phased, or deferrable paths.
- **Socratic Counter-Question:** "What third option—such as a thin adapter interface, a 2-week spike, or deferring the irreversible part—gives you 80% of the benefit with a fraction of the commitment?"
- **What to Verify:** Whether a reversible middle ground or explicit `Defer` option dominates both extremes.

## 5. Premature Optimization

- **Detection Cue:** Designing for 100x hypothetical scale, sub-millisecond tail latency, or multi-region active-active failover before validating actual load profiles or product-market fit.
- **Socratic Counter-Question:** "What is your measured current load, what concrete metric proves this bottleneck will hit within 6 months, and what simpler optimization buys you a year of headroom?"
- **What to Verify:** Observed production metrics or realistic load-test numbers rather than speculation.

## 6. Cargo Culting

- **Detection Cue:** Copying architecture patterns from hyperscalers ("Netflix/Google/OpenAI does it this way") without sharing their team size, traffic scale, compliance regime, or failure budget.
- **Socratic Counter-Question:** "Which specific organizational or scale constraint forced that company to adopt this pattern—and do you actually share that constraint?"
- **What to Verify:** Direct mapping between the adopted pattern and *this* team's real constraints.

## 7. Lock-in Blindness

- **Detection Cue:** Assuming "we can always migrate later" while coupling business logic directly to proprietary APIs, closed data formats, managed IAM primitives, or vendor-specific agent frameworks.
- **Socratic Counter-Question:** "If the vendor doubles prices or breaks SLA next quarter, walk through the exact files, data exports, and engineer-weeks required to switch—where does the migration get stuck?"
- **What to Verify:** Concrete exit boundary (adapter layer, open export format, realistic migration budget).

## 8. Security-by-Obscurity

- **Detection Cue:** Dismissing security, auth, or prompt-injection risks because "it's only internal," "it's behind a VPN," "only our team uses it," or "nobody knows the endpoint URL."
- **Socratic Counter-Question:** "Assume an attacker already has a compromised developer laptop, leaked token, or malicious document entering your pipeline—what stops them from pivoting or exfiltrating data?"
- **What to Verify:** Explicit defense-in-depth controls (authn/authz, least privilege, secret scoping, untrusted-input isolation).
