import { describe, expect, it } from "vitest";

import { ACTION_LABELS, STATUS_LABELS, availableActions } from "./status.js";

describe("availableActions", () => {
  it("чернетку та відхилений документ можна лише подати на погодження", () => {
    expect(availableActions("draft")).toEqual(["submit"]);
    expect(availableActions("rejected")).toEqual(["submit"]);
  });

  it("документ на погодженні можна погодити або відхилити", () => {
    expect(availableActions("in_review")).toEqual(["approve", "reject"]);
  });

  it("погоджений документ незмінний", () => {
    expect(availableActions("approved")).toEqual([]);
  });

  it("кожна дія та кожен статус мають підпис", () => {
    for (const status of Object.keys(STATUS_LABELS)) {
      for (const action of availableActions(status)) {
        expect(ACTION_LABELS[action]).toBeTruthy();
      }
    }
  });
});
