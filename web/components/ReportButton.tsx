"use client";

import { useId, useState, type FormEvent } from "react";

import { SearchError, sendReport } from "../lib/api.ts";
import type { Dictionary } from "../lib/i18n.ts";
import { REPORT_REASONS, type ReportReason } from "../lib/types.ts";

type State = "closed" | "open" | "sending" | "sent";

// "Report this offer" (docs/review/package-final.md, section 10). Nothing about
// the person who reports is asked or sent.
export function ReportButton({ text, offerId }: { text: Dictionary; offerId: number }) {
  const [state, setState] = useState<State>("closed");
  const [reason, setReason] = useState<ReportReason | null>(null);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState<string | null>(null);
  const name = useId();

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!reason) return;
    setState("sending");
    setFailed(null);
    try {
      await sendReport(offerId, reason, note.trim());
      setState("sent");
    } catch (error) {
      const code = error instanceof SearchError ? error.code : "generic";
      setFailed(text.errors[code]);
      setState("open");
    }
  }

  if (state === "sent") {
    return (
      <p className="report-sent" role="status">
        {text.report.sent}
      </p>
    );
  }
  if (state === "closed") {
    return (
      <button type="button" className="report-open" onClick={() => setState("open")}>
        {text.report.button}
      </button>
    );
  }
  return (
    <form className="report" onSubmit={send}>
      <fieldset>
        <legend>{text.report.title}</legend>
        {REPORT_REASONS.map((value) => (
          <label key={value}>
            <input
              type="radio"
              name={name}
              value={value}
              checked={reason === value}
              onChange={() => setReason(value)}
            />
            {text.report.reasons[value]}
          </label>
        ))}
      </fieldset>
      <label className="note">
        {text.report.note}
        <textarea
          rows={2}
          maxLength={500}
          dir="auto"
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
      </label>
      {failed && (
        <p className="notice old" role="alert">
          {failed}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="send" disabled={!reason || state === "sending"}>
          {text.report.send}
        </button>
        <button type="button" onClick={() => setState("closed")}>
          {text.report.cancel}
        </button>
      </div>
    </form>
  );
}
