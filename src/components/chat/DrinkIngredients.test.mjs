import { afterEach, expect, test } from "bun:test";
import { createElement } from "react";
import "../../test/setup-dom.mjs";

const { act, cleanup, fireEvent, render, screen, waitFor } = await import("@testing-library/react");
const { ValidationCard } = await import("./ValidationCard");
const originalFetch = globalThis.fetch;

afterEach(() => {
  cleanup();
  globalThis.fetch = originalFetch;
});

function renderJuice(extra = {}) {
  return render(
    createElement(ValidationCard, {
      operationId: "juice-review",
      status: "pending",
      onResolved() {},
      payload: {
        grupos: [
          {
            evento_tipo: "alimentacao",
            data: "2026-12-02",
            horario: "09:00",
            itens: [
              {
                id: "pao",
                item: "Pão integral",
                quantidade_estimada: "2 fatias",
                confirmado: true,
              },
              {
                id: "suco",
                item: "Suco funcional",
                quantidade_estimada: "500 ml",
                confirmado: true,
                bebida_preparada: true,
              },
              {
                id: "couve",
                item: "Couve",
                quantidade_estimada: "2 folhas",
                confirmado: true,
                ingrediente_de: "suco",
              },
              {
                id: "maca",
                item: "Maçã",
                quantidade_estimada: "1 unidade",
                confirmado: false,
                ingrediente_de: "suco",
              },
            ],
          },
        ],
      },
      ...extra,
    }),
  );
}

test("ingredientes do suco aparecem com a opção de acrescentar outro", () => {
  renderJuice();
  expect(screen.getByRole("button", { name: "Corrigir Couve" }).textContent).toContain("2 folhas");
  expect(screen.getByRole("checkbox", { name: "Incluir Maçã" }).getAttribute("aria-checked")).toBe(
    "false",
  );
  fireEvent.click(screen.getByRole("button", { name: /Ingrediente/ }));
  fireEvent.change(screen.getByLabelText("Item"), { target: { value: "Gengibre" } });
  fireEvent.change(screen.getByLabelText("Quantidade"), { target: { value: "1 rodela" } });
  fireEvent.click(screen.getByRole("button", { name: "OK" }));
  const names = screen
    .getAllByRole("button", { name: /^Corrigir / })
    .map((button) => button.getAttribute("aria-label"));
  expect(names).toEqual([
    "Corrigir Pão integral",
    "Corrigir Suco funcional",
    "Corrigir Couve",
    "Corrigir Maçã",
    "Corrigir Gengibre",
  ]);
});

test("remover o suco leva junto os ingredientes", async () => {
  renderJuice();
  fireEvent.pointerDown(screen.getByRole("button", { name: "Corrigir Suco funcional" }), {
    pointerType: "touch",
  });
  await act(() => new Promise((resolve) => setTimeout(resolve, 600)));
  fireEvent.click(screen.getByRole("button", { name: "Remover" }));
  expect(screen.queryByRole("button", { name: "Corrigir Couve" })).toBeNull();
  expect(screen.queryByRole("button", { name: /Ingrediente/ })).toBeNull();
  expect(screen.getByRole("button", { name: "Corrigir Pão integral" })).toBeTruthy();
});

test("ao salvar, cada ingrediente leva o nome do suco entre parênteses", async () => {
  let saved;
  let resolved;
  globalThis.fetch = async (_url, init) => {
    saved = JSON.parse(init.body);
    return new Response(JSON.stringify({ ok: true, record_refs: [] }), {
      headers: { "Content-Type": "application/json" },
    });
  };
  renderJuice({
    onResolved: (...args) => {
      resolved = args;
    },
  });
  fireEvent.click(screen.getByRole("button", { name: "Salvar" }));
  await waitFor(() => expect(resolved?.[0]).toBe("saved"));
  expect(saved.grupos[0].itens.map((item) => item.item)).toEqual([
    "Pão integral",
    "Suco funcional",
    "Couve (Suco funcional)",
  ]);
  // O card salvo continua mostrando o nome curto, recuado abaixo do suco.
  expect(screen.getByText("Couve")).toBeTruthy();
});
