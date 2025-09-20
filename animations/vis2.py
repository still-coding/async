from manim import *

class AsyncIOExample2(Scene):
    def construct(self):
        self.camera.background_color = "#1a1a1a"

        # Заголовок
        title = Text("Пример 2: CPU задача блокирует Event Loop", font_size=28)
        title.to_edge(UP, buff=0.3)
        self.add(title)

        # Создаем зоны
        self.create_zones()

        # Временная линия
        self.create_timeline()

        # Запускаем анимацию
        self.run_animation()

    def create_zones(self):
        """Создает зоны Python и ОС"""
        # Python зона
        self.python_rect = Rectangle(
            width=12, height=1.5,
            stroke_color=BLUE, stroke_width=2,
            fill_color=BLUE, fill_opacity=0.1
        )
        self.python_rect.move_to(UP * 2)

        # ОС зона
        self.os_rect = Rectangle(
            width=12, height=1.5,
            stroke_color=GREEN, stroke_width=2,
            fill_color=GREEN, fill_opacity=0.1
        )
        self.os_rect.move_to(DOWN * 0.5)

        # Подписи ВНУТРИ прямоугольников
        python_label = Text("Python Event Loop", font_size=14, color=BLUE, font="Hack Nerd Font")
        python_label.move_to(self.python_rect.get_top() + DOWN * 0.2)

        os_label = Text("Операционная система", font_size=14, color=GREEN, font="Hack Nerd Font")
        os_label.move_to(self.os_rect.get_top() + DOWN * 0.2)

        self.add(self.python_rect, self.os_rect, python_label, os_label)

        # Создаем стрелки для передачи управления
        self.create_control_arrows()

    def create_control_arrows(self):
        """Создает стрелки передачи управления"""
        python_bottom = self.python_rect.get_bottom()[1]
        os_top = self.os_rect.get_top()[1]

        # Стрелки
        down_start = np.array([-2.5, python_bottom, 0])
        down_end = np.array([-2.5, os_top, 0])
        self.arrow_down = Arrow(start=down_start, end=down_end, color=RED, buff=0.1)

        up_start = np.array([2.5, os_top, 0])
        up_end = np.array([2.5, python_bottom, 0])
        self.arrow_up = Arrow(start=up_start, end=up_end, color=ORANGE, buff=0.1)

        # Подписи
        center_y = (python_bottom + os_top) / 2

        self.arrow_down_label = Text("selector.select()\nблокировка",
                                   font_size=10, color=RED, font="Hack Nerd Font",
                                   background_stroke_width=2, background_stroke_color=BLACK)
        self.arrow_down_label.move_to([-4.8, center_y, 0])

        self.arrow_up_label = Text("событие готово\nпробуждение",
                                 font_size=10, color=ORANGE, font="Hack Nerd Font",
                                 background_stroke_width=2, background_stroke_color=BLACK)
        self.arrow_up_label.move_to([4.8, center_y, 0])

        # Изначально стрелки скрыты
        self.arrow_down.set_opacity(0)
        self.arrow_up.set_opacity(0)
        self.arrow_down_label.set_opacity(0)
        self.arrow_up_label.set_opacity(0)

        self.add(self.arrow_down, self.arrow_up, self.arrow_down_label, self.arrow_up_label)

    def create_timeline(self):
        """Создает временную линию"""
        timeline = Line(LEFT * 5, RIGHT * 5, stroke_width=3, color=YELLOW)
        timeline.move_to(DOWN * 2.5)

        # Временные метки для этого примера
        times = ["0s", "0.05s", "0.55s", "1.05s"]
        positions = [-5, -2, 2, 5]

        for time, pos in zip(times, positions):
            tick = Line(UP * 0.2, DOWN * 0.2, stroke_width=2, color=YELLOW)
            tick.move_to([pos, -2.5, 0])

            label = Text(time, font_size=14, color=YELLOW, font="Hack Nerd Font")
            label.next_to(tick, DOWN, buff=0.2)

            self.add(tick, label)

        self.time_pointer = Triangle()
        self.time_pointer.scale(0.3).rotate(PI)
        self.time_pointer.move_to([-5, -2.0, 0])

        self.add(timeline, self.time_pointer)

    def run_animation(self):
        """Основная анимация"""
        # Создаем три задачи
        io_task = Circle(radius=0.3, color=BLUE, fill_opacity=0.8)
        io_task.move_to(LEFT * 4 + UP * 2)

        cpu_task = Circle(radius=0.3, color=RED, fill_opacity=0.8)
        cpu_task.move_to(RIGHT * 3.5 + UP * 2)

        timer_task = Circle(radius=0.3, color=YELLOW, fill_opacity=0.8)
        timer_task.move_to(RIGHT * 4.5 + UP * 2)

        io_label = Text("HTTP\nI/O", font_size=9, color=WHITE, font="Hack Nerd Font")
        io_label.move_to(io_task.get_center())

        cpu_label = Text("CPU\nтask", font_size=9, color=WHITE, font="Hack Nerd Font")
        cpu_label.move_to(cpu_task.get_center())

        timer_label = Text("Timer\n0.5s", font_size=8, color=BLACK, font="Hack Nerd Font")
        timer_label.move_to(timer_task.get_center())

        # Показываем задачи
        self.play(
            FadeIn(io_task), FadeIn(cpu_task), FadeIn(timer_task),
            FadeIn(io_label), FadeIn(cpu_label), FadeIn(timer_label)
        )
        self.wait(1)

        # t=0s: Все задачи начинаются
        self.play(Circumscribe(self.python_rect))
        self.show_step("Все задачи начинаются", [-5, -2.0, 0])
        self.show_python_text("HTTP задача → создаём TCP сокет")
        self.wait(1)

        # I/O уходит в ОС
        self.show_control_transfer_down()
        self.play(Circumscribe(self.os_rect))
        self.show_os_text("DNS резолвинг, TCP handshake начинается")
        self.wait(1)

        # Возвращаемся к Python для CPU задачи
        self.show_control_transfer_up()
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("CPU задача начинается")
        self.wait(1)

        # ====== CPU БЛОКИРОВКА ======
        cpu_block = np.array([0, self.python_rect.get_top()[1] - 0.75, 0])
        # Стрелки
        cpu_blocking_overlay = Rectangle(
            width=13, height=2,
            stroke_color=RED, stroke_width=6,
            fill_color=RED, fill_opacity=0.5
        )
        cpu_blocking_overlay.move_to(cpu_block)

        blocking_text = Text(
            "❌ CPU ЗАДАЧА БЛОКИРУЕТ EVENT LOOP!\nОС готова, но Python не может проверить",
            font_size=16, color=WHITE, font="Hack Nerd Font",
            background_stroke_width=3, background_stroke_color=RED
        )
        blocking_text.move_to(cpu_block)

        # Анимация блокировки
        self.play(
            FadeIn(cpu_blocking_overlay),
            FadeIn(blocking_text),
            cpu_task.animate.scale(2).set_stroke(RED, width=4),
            # Блокируем стрелки
            self.arrow_down.animate.set_color(GRAY).set_opacity(0.3),
            self.arrow_up.animate.set_color(GRAY).set_opacity(0.3),
            run_time=2
        )

        # Добавляем крестики на стрелки
        cross1 = Text("x", font_size=24, color=RED, font="Hack Nerd Font")
        cross1.move_to([-2.5, 0.75, 0])
        cross2 = Text("x", font_size=24, color=RED, font="Hack Nerd Font")
        cross2.move_to([2.5, 0.75, 0])

        self.play(FadeIn(cross1), FadeIn(cross2))
        self.wait(3)  # Держим блокировку

        # t=0.05s: CPU завершается
        self.show_step("CPU задача завершается", [-2, -2.0, 0])

        # Убираем блокировку
        self.play(
            FadeOut(cpu_blocking_overlay),
            FadeOut(blocking_text),
            FadeOut(cross1), FadeOut(cross2),
            cpu_task.animate.scale(0.5).set_fill(GREEN, opacity=0.9),
            self.arrow_down.animate.set_color(RED).set_opacity(0),
            self.arrow_up.animate.set_color(ORANGE).set_opacity(0),
            run_time=1.5
        )

        # Timer task начинается
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("Timer задача начинается (таймер на 0.55s)")
        check_cpu = Text("✓", font_size=12, color=WHITE, font="Hack Nerd Font")
        check_cpu.move_to(cpu_task.get_center())
        self.play(Transform(cpu_label, check_cpu))
        self.wait(1)

        # TCP уже готов
        self.show_control_transfer_up()
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("HTTP соединение УЖЕ готово (простаивало 0.05s)")
        self.wait(1)

        # Отправляем HTTP запрос
        self.show_control_transfer_down()
        self.play(Circumscribe(self.os_rect))
        self.show_os_text("HTTP запрос отправлен с задержкой")
        self.wait(2)

        # t=0.55s: Timer срабатывает
        self.show_step("Таймер срабатывает", [2, -2.0, 0])
        self.show_control_transfer_up()
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("Обрабатываем таймер")

        # Завершение Timer
        self.play(timer_task.animate.set_fill(GREEN, opacity=0.9))
        check_timer = Text("✓", font_size=12, color=WHITE, font="Hack Nerd Font")
        check_timer.move_to(timer_task.get_center())
        self.play(Transform(timer_label, check_timer))
        self.wait(1)

        # Снова ждём HTTP ответ
        self.show_control_transfer_down()
        self.play(Circumscribe(self.os_rect))
        self.show_os_text("Ждём HTTP ответ от сервера")
        self.wait(2)

        # t=1.05s: HTTP ответ приходит
        self.show_step("HTTP ответ (с задержкой)", [5, -2.0, 0])
        self.show_control_transfer_up()
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("Обрабатываем HTTP ответ")

        # Завершение I/O
        self.play(io_task.animate.set_fill(GREEN, opacity=0.9))
        check_io = Text("✓", font_size=12, color=WHITE, font="Hack Nerd Font")
        check_io.move_to(io_task.get_center())
        self.play(Transform(io_label, check_io))
        self.wait(1)

        # Скрываем стрелки
        self.hide_control_arrows()

        # Финал с проблемой
        final_text = Text(
            "⚠️ Время выполнения: 1.05s вместо 1.0s\nCPU задача задержала всё на 0.05s!",
            font_size=18, color=ORANGE, font="Hack Nerd Font"
        )
        final_text.move_to(DOWN * 2.0)
        self.play(Transform(self.current_step, final_text))
        self.wait(4)

    def show_step(self, description, target_pos):
        """Показывает временной шаг"""
        self.play(self.time_pointer.animate.move_to(target_pos), run_time=1)

        step_text = Text(description, font_size=16, color=YELLOW, font="Hack Nerd Font")
        step_text.move_to(DOWN * 2.0)

        if hasattr(self, 'current_step'):
            self.play(Transform(self.current_step, step_text))
        else:
            self.current_step = step_text
            self.play(FadeIn(step_text))

    def show_python_text(self, text):
        """Показывает текст в Python зоне"""
        python_text = Text(text, font_size=12, color=BLUE, font="Hack Nerd Font")
        python_text.move_to(self.python_rect.get_center() + DOWN * 0.15)

        if hasattr(self, 'current_python'):
            self.play(Transform(self.current_python, python_text), run_time=0.8)
        else:
            self.current_python = python_text
            self.play(FadeIn(python_text), run_time=0.8)

    def show_os_text(self, text):
        """Показывает текст в ОС зоне"""
        os_text = Text(text, font_size=12, color=GREEN, font="Hack Nerd Font")
        os_text.move_to(self.os_rect.get_center() + DOWN * 0.15)

        if hasattr(self, 'current_os'):
            self.play(Transform(self.current_os, os_text), run_time=0.8)
        else:
            self.current_os = os_text
            self.play(FadeIn(os_text), run_time=0.8)

    def show_control_transfer_down(self):
        """Показывает передачу управления Python → ОС"""
        self.play(
            self.arrow_down.animate.set_opacity(1),
            self.arrow_down_label.animate.set_opacity(1),
            self.arrow_down.animate.scale(1.1),
            run_time=1
        )

        self.play(
            self.arrow_down.animate.scale(1/1.1).set_opacity(0.4),
            self.arrow_down_label.animate.set_opacity(0.4),
            run_time=0.8
        )

    def show_control_transfer_up(self):
        """Показывает передачу управления ОС → Python"""
        self.play(
            self.arrow_up.animate.set_opacity(1),
            self.arrow_up_label.animate.set_opacity(1),
            self.arrow_up.animate.scale(1.1),
            run_time=1
        )

        self.play(
            self.arrow_up.animate.scale(1/1.1).set_opacity(0.4),
            self.arrow_up_label.animate.set_opacity(0.4),
            run_time=0.8
        )

    def hide_control_arrows(self):
        """Скрывает все стрелки"""
        self.play(
            self.arrow_down.animate.set_opacity(0),
            self.arrow_up.animate.set_opacity(0),
            self.arrow_down_label.animate.set_opacity(0),
            self.arrow_up_label.animate.set_opacity(0),
            run_time=0.5
        )
