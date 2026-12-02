import { fill, moment } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Me } from "../lib/types.ts";
import { UsageMeter } from "./UsageMeter.tsx";

// End of the trial week, with its date.
export function TrialBanner({ lang, text, me }: { lang: Lang; text: Dictionary; me: Me | null }) {
  const until = me?.plan?.trial_until;
  if (!until) return null;
  return (
    <p className="notice trial">
      {fill(text.plan.trialEnds, { date: "⁨" + moment(lang, until) + "⁩" })}
    </p>
  );
}

// Before the first search: what is left of the limits, or what an account gives.
export function HomeStatus({ lang, text, me }: { lang: Lang; text: Dictionary; me: Me | null }) {
  if (!me?.accounts) return null;
  if (!me.user) return <p className="hint trial-new">{text.login.trial}</p>;
  if (!me.plan) return null;
  return (
    <div className="plan home-usage">
      <TrialBanner lang={lang} text={text} me={me} />
      <UsageMeter lang={lang} text={text} label={text.plan.photo} usage={me.plan.photo} />
      <UsageMeter lang={lang} text={text} label={text.plan.name} usage={me.plan.name} />
    </div>
  );
}
