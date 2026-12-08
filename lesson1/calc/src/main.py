import math
from dataclasses import field

import flet as ft


@ft.control
class CalcButton(ft.Button):
    expand: int = field(default_factory=lambda: 1)


@ft.control
class DigitButton(CalcButton):
    bgcolor: ft.Colors = ft.Colors.WHITE_24
    color: ft.Colors = ft.Colors.WHITE


@ft.control
class ActionButton(CalcButton):
    bgcolor: ft.Colors = ft.Colors.ORANGE
    color: ft.Colors = ft.Colors.WHITE


@ft.control
class ExtraActionButton(CalcButton):
    bgcolor: ft.Colors = ft.Colors.BLUE_GREY_100
    color: ft.Colors = ft.Colors.BLACK


@ft.control
class ScientificButton(CalcButton):
    # 科学計算ボタン(濃いめのグレー)
    bgcolor: ft.Colors = ft.Colors.WHITE_12
    color: ft.Colors = ft.Colors.WHITE


# 科学計算ボタンの並び(左側に2列×5行 = 10個。基本キーパッドの5行と高さが揃う)
SCIENTIFIC_ROWS = [
    ["x²", "√x"],
    ["1/x", "x!"],
    ["sin", "cos"],
    ["tan", "ln"],
    ["log", "π"],
]
SCIENTIFIC_KEYS = tuple(key for row in SCIENTIFIC_ROWS for key in row)


@ft.control
class CalculatorApp(ft.Container):
    def init(self):
        self.reset()
        self.width = 520
        self.bgcolor = ft.Colors.BLACK
        self.border_radius = ft.BorderRadius.all(20)
        self.padding = 20
        self.result = ft.Text(value="0", color=ft.Colors.WHITE, size=20)

        # 左側: 科学計算ボタン
        scientific_keypad = ft.Column(
            expand=2,
            controls=[
                ft.Row(
                    controls=[
                        ScientificButton(content=key, on_click=self.button_clicked)
                        for key in row
                    ]
                )
                for row in SCIENTIFIC_ROWS
            ],
        )

        # 右側: 元の基本キーパッド
        basic_keypad = ft.Column(
            expand=4,
            controls=[
                ft.Row(
                    controls=[
                        ExtraActionButton(content="AC", on_click=self.button_clicked),
                        ExtraActionButton(content="+/-", on_click=self.button_clicked),
                        ExtraActionButton(content="%", on_click=self.button_clicked),
                        ActionButton(content="/", on_click=self.button_clicked),
                    ]
                ),
                ft.Row(
                    controls=[
                        DigitButton(content="7", on_click=self.button_clicked),
                        DigitButton(content="8", on_click=self.button_clicked),
                        DigitButton(content="9", on_click=self.button_clicked),
                        ActionButton(content="*", on_click=self.button_clicked),
                    ]
                ),
                ft.Row(
                    controls=[
                        DigitButton(content="4", on_click=self.button_clicked),
                        DigitButton(content="5", on_click=self.button_clicked),
                        DigitButton(content="6", on_click=self.button_clicked),
                        ActionButton(content="-", on_click=self.button_clicked),
                    ]
                ),
                ft.Row(
                    controls=[
                        DigitButton(content="1", on_click=self.button_clicked),
                        DigitButton(content="2", on_click=self.button_clicked),
                        DigitButton(content="3", on_click=self.button_clicked),
                        ActionButton(content="+", on_click=self.button_clicked),
                    ]
                ),
                ft.Row(
                    controls=[
                        DigitButton(
                            content="0", expand=2, on_click=self.button_clicked
                        ),
                        DigitButton(content=".", on_click=self.button_clicked),
                        ActionButton(content="=", on_click=self.button_clicked),
                    ]
                ),
            ],
        )

        self.content = ft.Column(
            controls=[
                ft.Row(
                    controls=[self.result],
                    alignment=ft.MainAxisAlignment.END,
                ),
                # 科学計算(左) + 基本(右) を横に並べる
                ft.Row(controls=[scientific_keypad, basic_keypad]),
            ]
        )

    def button_clicked(self, e):
        data = e.control.content
        print(f"Button clicked with data = {data}")
        if self.result.value == "Error" or data == "AC":
            self.result.value = "0"
            self.reset()

        elif data in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "."):
            if self.result.value == "0" or self.new_operand:
                self.result.value = data
                self.new_operand = False
            else:
                self.result.value = self.result.value + data

        elif data in ("+", "-", "*", "/"):
            self.result.value = self.calculate(
                self.operand1, float(self.result.value), self.operator
            )
            self.operator = data
            if self.result.value == "Error":
                self.operand1 = "0"
            else:
                self.operand1 = float(self.result.value)
            self.new_operand = True

        elif data in SCIENTIFIC_KEYS:
            # 表示中の数値に対して即座に関数を適用する
            self.result.value = self.scientific(data, float(self.result.value))
            # 途中の演算(operator/operand1)は保持したまま、次の数字入力は新しい数として扱う
            self.new_operand = True

        elif data in ("="):
            self.result.value = self.calculate(
                self.operand1, float(self.result.value), self.operator
            )
            self.reset()

        elif data in ("%"):
            self.result.value = float(self.result.value) / 100
            self.reset()

        elif data in ("+/-"):
            if float(self.result.value) > 0:
                self.result.value = "-" + str(self.result.value)

            elif float(self.result.value) < 0:
                self.result.value = str(
                    self.format_number(abs(float(self.result.value)))
                )

        self.update()

    def format_number(self, num):
        if num % 1 == 0:
            return int(num)
        else:
            return num

    def scientific(self, func, x):
        """科学計算関数。三角関数はラジアン。計算できない場合は "Error" を返す。"""
        try:
            if func == "x²":
                value = x**2
            elif func == "√x":
                if x < 0:
                    return "Error"
                value = math.sqrt(x)
            elif func == "1/x":
                if x == 0:
                    return "Error"
                value = 1 / x
            elif func == "x!":
                # 階乗は0以上の整数のみ(170!を超えるとfloatに収まらない)
                if x < 0 or x % 1 != 0 or x > 170:
                    return "Error"
                value = math.factorial(int(x))
            elif func == "sin":
                value = math.sin(x)
            elif func == "cos":
                value = math.cos(x)
            elif func == "tan":
                value = math.tan(x)
            elif func == "ln":
                if x <= 0:
                    return "Error"
                value = math.log(x)
            elif func == "log":
                if x <= 0:
                    return "Error"
                value = math.log10(x)
            elif func == "π":
                value = math.pi
            else:
                return self.result.value
        except (ValueError, OverflowError):
            return "Error"

        # sin(π) = 1.2e-16 のような浮動小数点誤差を丸める
        return self.format_number(round(value, 10))

    def calculate(self, operand1, operand2, operator):
        if operator == "+":
            return self.format_number(operand1 + operand2)

        elif operator == "-":
            return self.format_number(operand1 - operand2)

        elif operator == "*":
            return self.format_number(operand1 * operand2)

        elif operator == "/":
            if operand2 == 0:
                return "Error"
            else:
                return self.format_number(operand1 / operand2)

    def reset(self):
        self.operator = "+"
        self.operand1 = 0
        self.new_operand = True


def main(page: ft.Page):
    page.title = "Appleの電卓のパクリ"
    # create application instance
    calc = CalculatorApp()

    # add application's root control to the page
    page.add(calc)


if __name__ == "__main__":
    ft.run(main)