import type { Item, ValidationGroup } from "@/lib/api-schemas";

// Ingredientes de suco/vitamina são salvos como linhas comuns de alimentação, com o nome
// da bebida entre parênteses: "Couve (Suco funcional)". O backend lê esse padrão para
// sugerir os ingredientes dos sucos da semana (backend/juice_ingredients.py).
export function ingredientRecordName(ingredient: string, drink: string) {
  // Parênteses no ingrediente atrapalhariam a leitura do padrão: "Leite (desnatado)"
  // vira "Leite desnatado".
  const name = ingredient.replace(/[()]/g, " ").replace(/\s+/g, " ").trim();
  const drinkName = drink.replace(/\s*\([^()]*\)\s*/g, " ").trim();
  return drinkName && name ? `${name} (${drinkName})` : name;
}

export function withIngredientRecordNames(groups: ValidationGroup[]): ValidationGroup[] {
  return groups.map((group) => {
    const drinks = new Map(group.itens.map((item) => [item.id, item.item]));
    return {
      ...group,
      itens: group.itens.map((item) => {
        const drink = item.ingrediente_de ? drinks.get(item.ingrediente_de) : undefined;
        return drink ? { ...item, item: ingredientRecordName(item.item, drink) } : item;
      }),
    };
  });
}

type DrinkOption = NonNullable<Item["opcoes_bebida"]>[number];

// Escolher uma bebida da semana para a "bebida batida": troca o nome e os ingredientes.
export function withDrinkChosen(
  items: Item[],
  drinkId: string,
  option: DrinkOption,
  newId: () => string,
): Item[] {
  const result: Item[] = [];
  for (const item of items) {
    if (item.ingrediente_de === drinkId) continue;
    if (item.id !== drinkId) {
      result.push(item);
      continue;
    }
    result.push({ ...item, item: option.nome, confirmado: true });
    for (const ingredient of option.ingredientes) {
      result.push({ id: newId(), ...ingredient, confirmado: true, ingrediente_de: drinkId });
    }
  }
  return result;
}

export function sameDrinkName(a: string, b: string) {
  const fold = (text: string) =>
    text
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
  return fold(a) === fold(b);
}

// Remover a bebida leva junto os ingredientes dela.
export function withoutItem(items: Item[], id: string): Item[] {
  return items.filter((item) => item.id !== id && item.ingrediente_de !== id);
}

// Novo ingrediente entra depois do último ingrediente da mesma bebida.
export function withIngredientAdded(items: Item[], drinkId: string, ingredient: Item): Item[] {
  let at = items.findIndex((item) => item.id === drinkId);
  if (at < 0) return [...items, ingredient];
  while (items[at + 1]?.ingrediente_de === drinkId) at += 1;
  return [...items.slice(0, at + 1), ingredient, ...items.slice(at + 1)];
}
