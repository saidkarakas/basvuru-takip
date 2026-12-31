import { readFileSync } from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import { ozet, yapilacak } from "../arayuz/kurallar.js";
const V = JSON.parse(readFileSync(new URL("ornekler.json", import.meta.url)));
for (const o of V.yapilacak) test(o.ad, () => assert.deepEqual(yapilacak(o.b, V.bugun), o.beklenen));
for (const o of V.ozet) test(o.ad, () => assert.deepEqual(ozet(o.liste), o.beklenen));
