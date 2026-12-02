import unittest

from backend.juice_ingredients import (
    drink_kind,
    expand_drinks,
    has_drinks,
    ingredients_in_name,
    suggested_ingredients,
)


def row(item, quantidade="", data="2026-12-01", horario="08:00"):
    return {"item": item, "quantidade": quantidade, "data": data, "horario": horario}


WEEK = [
    row("Suco funcional", "500 ml", "2026-12-01"),
    row("Couve (Suco funcional)", "2 folhas", "2026-12-01"),
    row("Limão (Suco funcional)", "1/2 unidade", "2026-12-01"),
    row("Gengibre (Suco funcional)", "1 rodela", "2026-12-01"),
    row("Couve (Suco funcional)", "1 folha", "2026-11-28"),
    row("Maçã (Suco funcional)", "1 unidade", "2026-11-28"),
    row("Banana (Vitamina)", "1 unidade", "2026-11-30"),
]


class DrinkKindTest(unittest.TestCase):
    def test_reconhece_suco_e_vitamina(self):
        self.assertEqual(drink_kind("Suco funcional"), "suco")
        self.assertEqual(drink_kind("Vitamina de banana"), "vitamina")
        self.assertEqual(drink_kind("Smoothie de morango"), "vitamina")

    def test_ignora_suplementos_ingredientes_e_outros_itens(self):
        self.assertIsNone(drink_kind("Vitamina D"))
        self.assertIsNone(drink_kind("Vitamina B12"))
        self.assertIsNone(drink_kind("Couve (Suco funcional)"))
        self.assertIsNone(drink_kind("Pão integral"))

    def test_le_ingredientes_escritos_no_nome(self):
        self.assertEqual(
            ingredients_in_name("Suco de couve, limão e gengibre"), ["Couve", "Limão", "Gengibre"],
        )
        self.assertEqual(ingredients_in_name("Vitamina de banana com aveia"), ["Banana", "Aveia"])
        self.assertEqual(ingredients_in_name("Suco funcional (couve, maçã)"), ["Couve", "Maçã"])
        self.assertEqual(ingredients_in_name("Suco verde"), [])


class SuggestedIngredientsTest(unittest.TestCase):
    def test_traz_ingredientes_da_semana_e_marca_os_do_ultimo_suco(self):
        suggestions = suggested_ingredients("Suco funcional", WEEK)
        self.assertEqual(
            [(s["item"], s["quantidade_estimada"], s["confirmado"]) for s in suggestions],
            [
                ("Couve", "2 folhas", True),
                ("Limão", "1/2 unidade", True),
                ("Gengibre", "1 rodela", True),
                ("Maçã", "1 unidade", False),
            ],
        )

    def test_suco_com_outro_nome_usa_todos_os_sucos_da_semana(self):
        names = [s["item"] for s in suggested_ingredients("Suco verde", WEEK)]
        self.assertEqual(names, ["Couve", "Limão", "Gengibre", "Maçã"])
        self.assertNotIn("Banana", names)

    def test_vitamina_nao_mistura_ingredientes_de_suco(self):
        suggestions = suggested_ingredients("Vitamina", WEEK)
        self.assertEqual([(s["item"], s["confirmado"]) for s in suggestions], [("Banana", True)])

    def test_ingredientes_do_nome_tem_prioridade_e_reaproveitam_quantidade(self):
        suggestions = suggested_ingredients("Suco de couve e laranja", WEEK)
        self.assertEqual(
            [(s["item"], s["quantidade_estimada"], s["confirmado"]) for s in suggestions],
            [("Couve", "2 folhas", True), ("Laranja", "", True)],
        )

    def test_aproveita_lista_antiga_no_nome_da_bebida(self):
        suggestions = suggested_ingredients("Suco funcional", [row("Suco funcional (couve, limão)")])
        self.assertEqual([s["item"] for s in suggestions], ["Couve", "Limão"])

    def test_sem_historico_nao_sugere_nada(self):
        self.assertEqual(suggested_ingredients("Suco funcional", []), [])


class ExpandDrinksTest(unittest.TestCase):
    def payload(self):
        return {
            "grupos": [
                {"evento_tipo": "alimentacao", "data": "2026-12-02", "horario": "09:00", "itens": [
                    {"id": "pao", "item": "Pão integral", "quantidade_estimada": "2 fatias",
                     "confirmado": True},
                    {"id": "suco", "item": "Suco funcional", "quantidade_estimada": "500 ml",
                     "confirmado": True},
                    {"id": "ovo", "item": "Ovo", "quantidade_estimada": "2", "confirmado": True},
                ]},
                {"evento_tipo": "hidratacao", "itens": [
                    {"id": "agua", "item": "Água", "quantidade_estimada": "300 ml",
                     "confirmado": True},
                ]},
            ],
        }

    def test_ingredientes_entram_logo_abaixo_da_bebida(self):
        payload = self.payload()
        self.assertTrue(has_drinks(payload))
        expanded = expand_drinks(payload, WEEK)
        items = expanded["grupos"][0]["itens"]
        self.assertEqual(
            [item["item"] for item in items],
            ["Pão integral", "Suco funcional", "Couve", "Limão", "Gengibre", "Maçã", "Ovo"],
        )
        self.assertTrue(items[1]["bebida_preparada"])
        self.assertTrue(all(item["ingrediente_de"] == "suco" for item in items[2:6]))
        self.assertNotIn("ingrediente_de", items[0])
        self.assertEqual(expanded["grupos"][1], payload["grupos"][1])

    def test_bebida_sem_historico_fica_marcada_para_receber_ingredientes(self):
        items = expand_drinks(self.payload(), [])["grupos"][0]["itens"]
        self.assertEqual(len(items), 3)
        self.assertTrue(items[1]["bebida_preparada"])

    def test_nao_duplica_quando_ja_tem_ingredientes(self):
        once = expand_drinks(self.payload(), WEEK)
        twice = expand_drinks(once, WEEK)
        self.assertEqual(len(twice["grupos"][0]["itens"]), len(once["grupos"][0]["itens"]))

    def test_sem_bebida_nao_busca_historico(self):
        self.assertFalse(has_drinks({"grupos": [{"evento_tipo": "alimentacao", "itens": [
            {"id": "x", "item": "Vitamina D", "quantidade_estimada": "1 cápsula",
             "confirmado": True},
        ]}]}))


if __name__ == "__main__":
    unittest.main()
