"use client";

import Link from "next/link";
import { Fragment, useCallback, useEffect, useRef, useState } from "react";

import { SearchError, searchName, searchPhoto, type ErrorCode } from "../lib/api.ts";
import { START, type Box } from "../lib/crop.ts";
import { direction, type Dictionary, type Lang } from "../lib/i18n.ts";
import { HOME } from "../lib/home-text.ts";
import { cropPhoto } from "../lib/image.ts";
import { track } from "../lib/track.ts";
import type { SearchResults } from "../lib/types.ts";
import { Cropper } from "./Cropper.tsx";
import { HeroStage } from "./home/HeroStage.tsx";
import { Layers } from "./home/Layers.tsx";
import { PayBlock, Ticker } from "./home/PayBlock.tsx";
import { PhotoDemo } from "./home/PhotoDemo.tsx";
import { PriceChart } from "./home/PriceChart.tsx";
import { HomeStatus, TrialBanner } from "./HomeStatus.tsx";
import { Login } from "./Login.tsx";
import { useMe } from "./useMe.ts";
import { QuotaWall } from "./QuotaWall.tsx";
import { Results } from "./Results.tsx";

type View = "home" | "crop" | "results";
type Kind = "photo" | "name";
type State =
  | { status: "loading" }
  | { status: "error"; code: ErrorCode; detail?: Record<string, unknown> }
  | { status: "done"; results: SearchResults };

export function SearchApp({ lang, text }: { lang: Lang; text: Dictionary }) {
  const [view, setView] = useState<View>("home");
  const [photo, setPhoto] = useState<{ file: File; url: string } | null>(null);
  const [box, setBox] = useState<Box>(START);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<Kind>("photo");
  const [state, setState] = useState<State>({ status: "loading" });
  const { me, refresh } = useMe();
  // Only the answer of the latest search is shown.
  const latest = useRef(0);
  const again = useRef<() => Promise<SearchResults>>(null);
  const picker = useRef<HTMLInputElement>(null);

  // The phone's back button returns to the start, not out of the application.
  const open = useCallback((next: View) => {
    if (window.history.state?.lguitou) {
      window.history.replaceState({ ...window.history.state, lguitou: next }, "");
    } else {
      window.history.pushState({ ...window.history.state, lguitou: next }, "");
    }
    setView(next);
    window.scrollTo(0, 0);
  }, []);

  useEffect(() => {
    const back = (event: PopStateEvent) => {
      // Closing an enlarged photo returns to the results.
      if (event.state?.lguitou === "results") {
        setView("results");
        return;
      }
      latest.current += 1;
      setView("home");
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, []);

  // The counters follow the searches: ask again when a search ended or the home returns.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (view === "home" || state.status !== "loading") refresh();
  }, [view, state.status, refresh]);

  useEffect(() => {
    if (!photo) return;
    return () => URL.revokeObjectURL(photo.url);
  }, [photo]);

  async function run(search: () => Promise<SearchResults>, searched: Kind) {
    const mine = ++latest.current;
    again.current = search;
    setKind(searched);
    setState({ status: "loading" });
    open("results");
    let next: State;
    try {
      next = { status: "done", results: await search() };
      // The event has a name only: the words of the search stay here.
      track("Search");
    } catch (error) {
      const code = error instanceof SearchError ? error.code : "generic";
      next = {
        status: "error",
        code,
        detail: error instanceof SearchError ? error.detail : undefined,
      };
    }
    if (mine === latest.current) setState(next);
  }

  function choose(file: File | undefined) {
    if (!file) return;
    setPhoto({ file, url: URL.createObjectURL(file) });
    setBox(START);
    open("crop");
  }

  function cropAndSearch() {
    if (!photo) return;
    const { file } = photo;
    void run(async () => {
      let small: Blob;
      try {
        small = await cropPhoto(file, box);
      } catch {
        throw new SearchError("bad_image");
      }
      return searchPhoto(small);
    }, "photo");
  }

  const back = (
    <button type="button" className="back" onClick={() => window.history.back()}>
      {text.back}
    </button>
  );

  if (view === "crop" && photo) {
    return (
      <section className="crop">
        {back}
        <h1>{text.cropTitle}</h1>
        <Cropper
          src={photo.url}
          box={box}
          onChange={setBox}
          onError={() => {
            again.current = null;
            setState({ status: "error", code: "bad_image" });
            open("results");
          }}
          areaLabel={text.cropArea}
          handleLabel={text.cropHandle}
        />
        <button type="button" className="primary" onClick={cropAndSearch}>
          {text.cropSearch}
        </button>
      </section>
    );
  }

  if (view === "results") {
    return (
      <section aria-live="polite">
        {back}
        {state.status === "loading" && (
          <>
            {kind === "photo" && photo && (
              <div className="scan" aria-hidden="true">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={photo.url} alt="" />
                <i className="laser" />
              </div>
            )}
            <p className="loading">{text.loading}</p>
          </>
        )}
        {state.status === "error" && state.code === "auth_required" && (
          // The photo or the words stay in memory: the search goes on by itself.
          <Login
            lang={lang}
            text={text}
            title={text.login.title}
            stay
            onDone={() => again.current && void run(again.current, kind)}
          />
        )}
        {state.status === "error" && state.code !== "auth_required" && (
          <div className="notice" role="alert">
            <p>{text.errors[state.code]}</p>
            {(state.code === "quota_week" || state.code === "quota_month") && (
              <QuotaWall lang={lang} text={text} code={state.code} detail={state.detail} />
            )}
            {again.current && (state.code === "network" || state.code === "generic") && (
              <button
                type="button"
                className="primary"
                onClick={() => again.current && void run(again.current, kind)}
              >
                {text.retry}
              </button>
            )}
          </div>
        )}
        {state.status === "done" && (
          <>
            <TrialBanner lang={lang} text={text} me={me} />
            <Results lang={lang} text={text} results={state.results} kind={kind} />
          </>
        )}
        {(state.status === "done" ||
          (state.status === "error" && state.code !== "auth_required")) &&
          kind === "photo" && photo && again.current && (
          <button type="button" className="more" onClick={() => open("crop")}>
            {text.cropAgain}
          </button>
        )}
      </section>
    );
  }

  const home = HOME[lang];
  return (
    <div className="home">
      <section className="hero">
        <div className="wrap hero-grid">
          <div className="hero-text">
            <p className="eyebrow">{home.eyebrow}</p>
            <p className="wordmark" aria-hidden="true">
              {text.brand}
              <span>!</span>
            </p>
            <h1>
              {text.tagline.split("…").map((part, index) => (
                <Fragment key={part}>
                  {index > 0 && <span>…</span>}
                  {part}
                </Fragment>
              ))}
            </h1>
            <p>{text.subtitle}</p>
            <p className="strong">{text.contactFree}</p>
            <HomeStatus lang={lang} text={text} me={me} />
          <label className="primary photo">
            {text.photoButton}
            <input
              ref={picker}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="visually-hidden"
              onChange={(event) => {
                choose(event.target.files?.[0]);
                // The same file can be chosen again.
                event.target.value = "";
              }}
            />
          </label>
          <p className="hint">{text.privacy}</p>
          <form
            className="name"
            role="search"
            onSubmit={(event) => {
              event.preventDefault();
              const words = query.trim();
              if (words) void run(() => searchName(words), "name");
            }}
          >
            <label htmlFor="q">{text.orName}</label>
            <div>
              <input
                id="q"
                type="search"
                // Empty: the placeholder follows the page. Typed: the words decide.
                dir={query ? "auto" : direction(lang)}
                value={query}
                maxLength={200}
                placeholder={text.placeholder}
                enterKeyHint="search"
                onChange={(event) => setQuery(event.target.value)}
              />
              <button type="submit">{text.searchButton}</button>
            </div>
          </form>
          <Link href={`/${lang}/today`} className="today-link">
            {text.today.link}
          </Link>
          <Link href={`/${lang}/saved`} className="today-link">
            {text.saved.link}
          </Link>
          <Link href={`/${lang}/alerts`} className="today-link">
            {text.alerts.link}
          </Link>
          </div>
          <HeroStage lang={lang} home={home} />
        </div>
      </section>
      <Ticker home={home} />
      <PhotoDemo
        lang={lang}
        home={home}
        onOwn={() => {
          window.scrollTo(0, 0);
          picker.current?.click();
        }}
      />
      <Layers lang={lang} home={home} />
      <PriceChart lang={lang} home={home} />
      <PayBlock lang={lang} home={home} />
    </div>
  );
}
