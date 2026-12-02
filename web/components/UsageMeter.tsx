import { moment } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Usage } from "../lib/types.ts";

// What is left of the week and of the 30 days, for one kind of search.
export function UsageMeter({
  lang,
  text,
  label,
  usage,
}: {
  lang: Lang;
  text: Dictionary;
  label: string;
  usage: Usage;
}) {
  const rows = [
    [text.plan.week, usage.week_left, usage.week_limit, usage.week_resets_at],
    [text.plan.month, usage.month_left, usage.month_limit, usage.month_resets_at],
  ] as const;
  return (
    <div className="usage">
      <h3>{label}</h3>
      <ul>
        {rows.map(([name, left, limit, resets]) => (
          <li key={name}>
            <span>{name}</span>{" "}
            <strong>
              <bdi dir="ltr">
                {left} / {limit}
              </bdi>
            </strong>{" "}
            <small>
              {text.plan.left}, {text.plan.resets} <bdi>{moment(lang, resets)}</bdi>
            </small>
            <progress max={limit} value={left} aria-hidden="true" />
          </li>
        ))}
      </ul>
    </div>
  );
}
