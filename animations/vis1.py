from manim import *

class AsyncIOExample1(Scene):
    def construct(self):
        self.camera.background_color = "#1a1a1a"

        # Заголовок
        title = Text("Пример 1: Две I/O корутины", font_size=32, color=WHITE)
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
        self.python_rect.move_to(UP * 2)  # Сдвигаем выше

        # ОС зона
        self.os_rect = Rectangle(
            width=12, height=1.5,
            stroke_color=GREEN, stroke_width=2,
            fill_color=GREEN, fill_opacity=0.1
        )
        self.os_rect.move_to(DOWN * 0.5)  # Сдвигаем ниже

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
        # Координаты для стрелок - больше пространства между блоками
        python_bottom = self.python_rect.get_bottom()[1]
        os_top = self.os_rect.get_top()[1]

        # Теперь между блоками расстояние: от 1.25 до 0.75 = 1.5 единицы пространства

        # Стрелка Python → ОС (красная, слева)
        down_start = np.array([-2.5, python_bottom, 0])  # Начинаем чуть ниже блока
        down_end = np.array([-2.5, os_top, 0])  # Заканчиваем с отступом от блока

        # down_line = Line(down_start, down_end, color=RED, stroke_width=5)
        # down_triangle = Triangle(color=RED, fill_opacity=1, stroke_width=0)
        # down_triangle.scale(0.12).move_to(np.array([-2.5, os_top + 0.1, 0])).rotate(PI)

        self.arrow_down = Arrow(start=down_start, end=down_end, color=RED, buff=0.1)

        # Стрелка ОС → Python (оранжевая, справа)
        up_start = np.array([2.5, os_top, 0])  # Начинаем чуть выше блока
        up_end = np.array([2.5, python_bottom, 0])  # Заканчиваем с отступом

        self.arrow_up = Arrow(start=up_start, end=up_end, color=ORANGE, buff=0.1)

        # Подписи - размещаем в центре между блоками
        center_y = (python_bottom + os_top) / 2  # Центр между блоками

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
        # Основная линия - сдвигаем ещё ниже
        timeline = Line(LEFT * 5, RIGHT * 5, stroke_width=3, color=YELLOW)
        timeline.move_to(DOWN * 2.5)

        # Временные метки
        times = ["0s", "0.1s", "1.0s", "2.0s"]
        positions = [-5, -2, 2, 5]

        for time, pos in zip(times, positions):
            # Метка
            tick = Line(UP * 0.2, DOWN * 0.2, stroke_width=2, color=YELLOW)
            tick.move_to([pos, -2.5, 0])

            # Подпись
            label = Text(time, font_size=14, color=YELLOW, font="Hack Nerd Font")
            label.next_to(tick, DOWN, buff=0.2)

            self.add(tick, label)

        # Указатель времени
        self.time_pointer = Triangle()
        self.time_pointer.scale(0.3).rotate(PI)
        self.time_pointer.move_to([-5, -2.0, 0])

        self.add(timeline, self.time_pointer)

    def run_animation(self):
        """Основная анимация"""
        # Создаем корутины - корректируем позиции для новых прямоугольников
        task1 = Circle(radius=0.35, color=PINK, fill_opacity=0.8)
        task1.move_to(LEFT * 4 + UP * 2)  # Обновляем Y координату

        task2 = Circle(radius=0.35, color=PURPLE, fill_opacity=0.8)
        task2.move_to(RIGHT * 4 + UP * 2)  # Обновляем Y координату

        task1_label = Text("HTTP\nAPI1", font_size=10, color=WHITE, font="Hack Nerd Font")
        task1_label.move_to(task1.get_center())

        task2_label = Text("HTTP\nAPI2", font_size=10, color=WHITE, font="Hack Nerd Font")
        task2_label.move_to(task2.get_center())

        # Показываем корутины
        self.play(FadeIn(task1), FadeIn(task2), FadeIn(task1_label), FadeIn(task2_label))
        self.wait(1)

        # t=0s
        self.play(Circumscribe(self.python_rect))
        self.show_step("Корутины начинаются", [-5, -2.0, 0])
        self.show_python_text("Создаём TCP сокеты, регистрируем в selector")
        self.wait(1)

        # Показываем передачу управления Python → ОС
        self.show_control_transfer_down("Передача управления в ОС")
        self.play(Circumscribe(self.os_rect))
        self.show_os_text("DNS резолвинг, начало TCP handshake")
        self.wait(2)

        # t=0.1s
        self.show_step("TCP соединения готовы", [-2, -2.0, 0])
        self.show_os_text("TCP handshake завершён → будит Python поток")
        self.wait(1)

        # Показываем передачу управления ОС → Python
        self.show_control_transfer_up("Пробуждение Python потока")
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("Отправляем HTTP запросы, ждём ответы")
        self.wait(1)

        # Снова передача в ОС для ожидания ответов
        self.show_control_transfer_down("Ожидание HTTP ответов")
        self.play(Circumscribe(self.os_rect))
        self.show_os_text("Мониторим сокеты, ждём входящие данные")
        self.wait(2)

        # t=1.0s
        self.show_step("Ответ от API2", [2, -2.0, 0])
        self.show_os_text("Данные от API2 пришли → будит Python поток")
        self.wait(1)

        self.show_control_transfer_up("Обработка ответа API2")
        self.play(Circumscribe(self.python_rect))
        self.show_python_text("Python: Обрабатываем ответ API2")

        # Подсвечиваем завершение API2
        self.play(task2.animate.set_fill(GREEN, opacity=0.9))
        check2 = Text("✓", font_size=16, color=WHITE, font="Hack Nerd Font")
        check2.move_to(task2.get_center())
        self.play(Transform(task2_label, check2))
        self.wait(1)

        # Снова ждём API1
        self.show_control_transfer_down("Ожидание API1")
        self.show_os_text("Продолжаем ждать данные от API1")
        self.wait(2)

        # t=2.0s
        self.show_step("Ответ от API1", [5, -2.0, 0])
        self.show_os_text("Данные от API1 пришли → будит Python поток")
        self.wait(1)

        self.show_control_transfer_up("Обработка ответа API1")
        self.show_python_text("Обрабатываем ответ API1")

        # Подсвечиваем завершение API1
        self.play(task1.animate.set_fill(GREEN, opacity=0.9))
        check1 = Text("✓", font_size=16, color=WHITE, font="Hack Nerd Font")
        check1.move_to(task1.get_center())
        self.play(Transform(task1_label, check1))
        self.wait(1)

        # Скрываем стрелки
        self.hide_control_arrows()

        # Финал
        final_text = Text("Обе корутины завершены!", font_size=22, color=GREEN, font="DejaVu Sans")
        final_text.move_to(DOWN * 2.0)  # Обновляем позицию
        self.play(Transform(self.current_step, final_text))
        self.wait(3)

    def show_control_transfer_down(self, description):
        """Показывает передачу управления Python → ОС"""
        # Показываем стрелку вниз с эффектом
        self.play(
            self.arrow_down.animate.set_opacity(1),
            self.arrow_down_label.animate.set_opacity(1),
            # Добавляем небольшую анимацию масштабирования для привлечения внимания
            self.arrow_down.animate.scale(1.1),
            run_time=1
        )

        # Возвращаем размер и делаем полупрозрачной
        self.play(
            self.arrow_down.animate.scale(1/1.1).set_opacity(0.4),
            self.arrow_down_label.animate.set_opacity(0.4),
            run_time=0.8
        )

    def show_control_transfer_up(self, description):
        """Показывает передачу управления ОС → Python"""
        # Показываем стрелку вверх с эффектом
        self.play(
            self.arrow_up.animate.set_opacity(1),
            self.arrow_up_label.animate.set_opacity(1),
            # Добавляем анимацию масштабирования
            self.arrow_up.animate.scale(1.1),
            run_time=1
        )

        # Возвращаем размер и делаем полупрозрачной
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

    def show_step(self, description, target_pos):
        """Показывает временной шаг"""
        # Двигаем указатель
        self.play(self.time_pointer.animate.move_to(target_pos), run_time=1)

        # Показываем описание НАД timeline
        step_text = Text(description, font_size=16, color=YELLOW, font="Hack Nerd Font")
        step_text.move_to(DOWN * 2.0)  # Обновляем позицию для новых прямоугольников

        if hasattr(self, 'current_step'):
            self.play(Transform(self.current_step, step_text))
        else:
            self.current_step = step_text
            self.play(FadeIn(step_text))

    def show_python_text(self, text):
        """Показывает текст в Python зоне"""
        python_text = Text(text, font_size=13, color=BLUE, font="Hack Nerd Font")
        python_text.move_to(self.python_rect.get_center() + DOWN * 0.15)  # Обновляем позицию

        if hasattr(self, 'current_python'):
            self.play(Transform(self.current_python, python_text), run_time=0.8)
        else:
            self.current_python = python_text
            self.play(FadeIn(python_text), run_time=0.8)

    def show_os_text(self, text):
        """Показывает текст в ОС зоне"""
        os_text = Text(text, font_size=13, color=GREEN, font="Hack Nerd Font")
        os_text.move_to(self.os_rect.get_center() + DOWN * 0.15)  # Обновляем позицию

        if hasattr(self, 'current_os'):
            self.play(Transform(self.current_os, os_text), run_time=0.8)
        else:
            self.current_os = os_text
            self.play(FadeIn(os_text), run_time=0.8)
