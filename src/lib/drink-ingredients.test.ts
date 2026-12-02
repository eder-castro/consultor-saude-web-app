import { strict as assert } from "node:assert";
import { test } from "node:test";
import { ingredientRecordName, withIngredientAdded, withoutItem } from "./drink-ingredients";

const item = (id: string, ingrediente_de?: string) => ({
  id,
  item: id,
  quantidade_estimada: "",
  confirmado: true,
  ...(ingrediente_de ? { ingrediente_de } : {}),
});

test("nome salvo do ingrediente leva a bebida entre parênteses", () => {
  assert.equal(ingredientRecordName(" Couve ", "Suco funcional"), "Couve (Suco funcional)");
  assert.equal(
    ingredientRecordName("Leite (desnatado)", "Vitamina (banana)"),
    "Leite desnatado (Vitamina)",
  );
});

test("ingrediente novo entra depois dos outros da mesma bebida", () => {
  const items = [item("suco"), item("couve", "suco"), item("pao")];
  assert.deepEqual(
    withIngredientAdded(items, "suco", item("limao", "suco")).map((i) => i.id),
    ["suco", "couve", "limao", "pao"],
  );
  assert.deepEqual(
    withoutItem(items, "suco").map((i) => i.id),
    ["pao"],
  );
});
