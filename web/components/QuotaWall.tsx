import Link from "next/link";

import { moment } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";

// A limit of the plan is reached: when searches come back, and the next plan.
export function QuotaWall({
  lang,
  text,
  code,
  detail,
}: {
  lang: Lang;
  text: Dictionary;
  code: "quota_week" | "quota_month";
  detail?: Record<string, unknown>;
}) {
  const usage = detail?.usage as Record<string, unknown> | undefined;
  const back = usage?.[code === "quota_week" ? "week_resets_at" : "month_resets_at"];
  const when = typeof back === "string" ? moment(lang, back) : "";
  return (
    <>
      {when && (
        <p>
          {text.wall.back} <bdi>{when}</bdi>.
        </p>
      )}
      <Link className="primary" href={`/${lang}/account#plans`}>
        {text.more.see}
      </Link>
    </>
  );
}
