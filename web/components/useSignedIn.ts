"use client";

import { useEffect, useState } from "react";

import { fetchMe } from "../lib/api.ts";

// One question to the API per page load: true when someone is signed in.
let asked: Promise<boolean> | null = null;

export function useSignedIn(): boolean {
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => {
    let alive = true;
    asked ??= fetchMe()
      .then((me) => me.accounts && me.user !== null)
      .catch(() => {
        // Ask again next time.
        asked = null;
        return false;
      });
    void asked.then((value) => alive && setSignedIn(value));
    return () => {
      alive = false;
    };
  }, []);
  return signedIn;
}
