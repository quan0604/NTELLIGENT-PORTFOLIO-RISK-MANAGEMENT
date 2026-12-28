import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { EMPTY_COPILOT_PROMPT_HINT, ScriptEditor } from "./ScriptEditor";

describe("ScriptEditor copilot empty prompt UX", () => {
  it("keeps Tạo bằng AI clickable when prompt is empty and exports empty-prompt hint", () => {
    expect(EMPTY_COPILOT_PROMPT_HINT).toContain("Hãy nhập mô tả");
    const html = renderToStaticMarkup(
      <ScriptEditor
        code='//@version=5\nindicator("Test")'
        selectedTemplateId="ma_cross"
        selectedSavedName={null}
        compileError={null}
        saveError={null}
        saveConflict={false}
        compiledActive={null}
        saving={false}
        canSave={true}
        onSelectTemplate={vi.fn()}
        onCodeChange={vi.fn()}
        onRun={vi.fn()}
        onSave={vi.fn()}
        onCopilotCreate={vi.fn()}
      />,
    );

    const createBtnMatch = html.match(/<button[^>]*>[\s\S]*?Tạo bằng AI[\s\S]*?<\/button>/);
    expect(createBtnMatch).not.toBeNull();
    expect(createBtnMatch?.[0]).not.toContain("disabled");
  });

  it("disables Tạo bằng AI only while copilotRunning is true", () => {
    const html = renderToStaticMarkup(
      <ScriptEditor
        code='//@version=5\nindicator("Test")'
        selectedTemplateId="ma_cross"
        selectedSavedName={null}
        compileError={null}
        saveError={null}
        saveConflict={false}
        compiledActive={null}
        saving={false}
        canSave={true}
        copilotRunning={true}
        onSelectTemplate={vi.fn()}
        onCodeChange={vi.fn()}
        onRun={vi.fn()}
        onSave={vi.fn()}
        onCopilotCreate={vi.fn()}
      />,
    );

    const createBtnMatch = html.match(/<button[^>]*>[\s\S]*?Tạo bằng AI[\s\S]*?<\/button>/);
    expect(createBtnMatch?.[0]).toContain("disabled");
  });
});
