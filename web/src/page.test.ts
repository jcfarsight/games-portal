// @vitest-environment node
import { expect, it } from "vitest";
import aws from "../aws.json";
import config, { RULES } from "../vite.config";

it("lives under /games-portal/, where GitHub Pages puts it", () => {
  expect(config.base).toBe("/games-portal/");
});

it("tells the browser to refuse code and pictures from any other site", () => {
  for (const rule of ["default-src 'none'", "script-src 'self'", "img-src 'self' blob:"]) {
    expect(RULES.split("; ")).toContain(rule);
  }
  // The release fills in the address, so this has to hold both before and after it.
  expect(RULES.split("; ")).toContain(`connect-src ${aws.address || "'none'"}`);
  expect(JSON.stringify(config.plugins)).toContain("security-rules");
});
