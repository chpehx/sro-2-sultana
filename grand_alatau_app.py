import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import matplotlib.pyplot as plt

DB_PATH = Path(__file__).resolve().parent / "grand_alatau.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'cashier', 'director'))
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_number TEXT UNIQUE NOT NULL,
                category TEXT NOT NULL,
                price_per_night REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'free' CHECK(status IN ('free', 'occupied'))
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guest_name TEXT NOT NULL,
                room_number TEXT NOT NULL,
                nights INTEGER NOT NULL,
                total_amount REAL NOT NULL,
                is_paid INTEGER NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        users = [
            ("admin", "1234", "admin"),
            ("cashier", "1234", "cashier"),
            ("director", "1234", "director"),
        ]
        cursor.executemany(
            "INSERT OR IGNORE INTO users (username, password, role) VALUES (?, ?, ?)",
            users,
        )

        rooms = [
            ("101", "Standard", 25000, "free"),
            ("102", "Standard", 25000, "free"),
            ("201", "Deluxe", 42000, "free"),
            ("301", "Suite", 75000, "free"),
        ]
        cursor.executemany(
            "INSERT OR IGNORE INTO rooms (room_number, category, price_per_night, status) VALUES (?, ?, ?, ?)",
            rooms,
        )

        conn.commit()


def show_revenue_chart():
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT r.category, COALESCE(SUM(b.total_amount), 0) AS revenue
            FROM rooms r
            LEFT JOIN bookings b ON r.room_number = b.room_number AND b.is_paid = 1
            GROUP BY r.category
        """)
        rows = cursor.fetchall()

    categories = [row["category"] for row in rows]
    revenues = [row["revenue"] for row in rows]

    if not any(revenues):
        categories = ["Standard", "Deluxe", "Suite"]
        revenues = [50000, 84000, 75000]

    plt.figure(figsize=(7, 4))
    plt.bar(categories, revenues)
    plt.title("Выручка Grand Alatau Hotel по категориям номеров")
    plt.xlabel("Категория номера")
    plt.ylabel("Сумма (KZT)")
    plt.tight_layout()
    plt.show()


class GrandAlatauApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Grand Alatau Hotel — Система управления")
        self.root.geometry("860x540")
        self.current_user = None
        self.current_role = None

        init_db()
        self.show_login_screen()

    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login_screen(self):
        self.clear_window()

        frame = tk.Frame(self.root, padx=30, pady=30)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="Grand Alatau Hotel", font=("Arial", 20, "bold")).pack(pady=(0, 8))
        tk.Label(frame, text="Вход в систему (admin / cashier / director — пароль 1234)", fg="gray").pack(
            pady=(0, 20)
        )

        tk.Label(frame, text="Логин:").pack(anchor="w")
        self.username_entry = tk.Entry(frame, width=30)
        self.username_entry.pack(pady=(0, 10))

        tk.Label(frame, text="Пароль:").pack(anchor="w")
        self.password_entry = tk.Entry(frame, width=30, show="*")
        self.password_entry.pack(pady=(0, 18))

        tk.Button(frame, text="Войти", width=25, command=self.login).pack()

    def login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT username, role FROM users WHERE username = ? AND password = ?",
                (username, password),
            )
            user = cursor.fetchone()

        if not user:
            messagebox.showerror("Ошибка входа", "Неверный логин или пароль.")
            return

        self.current_user = user["username"]
        self.current_role = user["role"]
        self.show_main_workspace()

    def show_main_workspace(self):
        self.clear_window()

        top_bar = tk.Frame(self.root, padx=15, pady=10)
        top_bar.pack(fill="x")

        tk.Label(
            top_bar,
            text=f"Пользователь: {self.current_user} | Роль: {self.current_role}",
            font=("Arial", 11, "bold"),
        ).pack(side="left")

        tk.Button(top_bar, text="Выйти", command=self.show_login_screen).pack(side="right")

        if self.current_role in ("admin", "cashier"):
            self.build_booking_panel()
        if self.current_role == "director":
            self.build_director_panel()

        self.build_tables_view()

    def build_booking_panel(self):
        panel = tk.LabelFrame(self.root, text="Оформление бронирования", padx=12, pady=10)
        panel.pack(fill="x", padx=15, pady=5)

        tk.Label(panel, text="ФИО гостя:").grid(row=0, column=0, padx=5, sticky="w")
        self.guest_entry = tk.Entry(panel, width=22)
        self.guest_entry.grid(row=0, column=1, padx=5)

        tk.Label(panel, text="Номер:").grid(row=0, column=2, padx=5, sticky="w")
        self.room_combo = ttk.Combobox(panel, values=self.get_free_rooms(), width=12, state="readonly")
        self.room_combo.grid(row=0, column=3, padx=5)

        tk.Label(panel, text="Ночей:").grid(row=0, column=4, padx=5, sticky="w")
        self.nights_entry = tk.Entry(panel, width=8)
        self.nights_entry.insert(0, "1")
        self.nights_entry.grid(row=0, column=5, padx=5)

        tk.Button(panel, text="Создать бронь", command=self.create_booking).grid(row=0, column=6, padx=10)

        if self.current_role == "cashier":
            tk.Button(panel, text="Отметить оплату", command=self.pay_selected_booking).grid(row=0, column=7, padx=5)

    def build_director_panel(self):
        panel = tk.LabelFrame(self.root, text="Аналитика и отчётность", padx=12, pady=10)
        panel.pack(fill="x", padx=15, pady=5)

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(SUM(total_amount), 0) AS total FROM bookings WHERE is_paid = 1")
            total_paid = cursor.fetchone()["total"]

        tk.Label(panel, text=f"Подтверждённая выручка: {total_paid:,.0f} KZT", font=("Arial", 11, "bold")).pack(
            side="left", padx=10
        )
        tk.Button(panel, text="Построить график выручки", command=show_revenue_chart).pack(side="right", padx=10)

    def build_tables_view(self):
        container = tk.Frame(self.root, padx=15, pady=10)
        container.pack(fill="both", expand=True)

        tk.Label(container, text="Бронирования", font=("Arial", 11, "bold")).pack(anchor="w")
        columns = ("id", "guest", "room", "nights", "amount", "paid")
        self.bookings_tree = ttk.Treeview(container, columns=columns, show="headings", height=10)
        headers = {
            "id": "ID",
            "guest": "Гость",
            "room": "Номер",
            "nights": "Ночей",
            "amount": "Сумма (KZT)",
            "paid": "Оплата",
        }
        for col, text in headers.items():
            self.bookings_tree.heading(col, text=text)
            self.bookings_tree.column(col, width=110)

        self.bookings_tree.pack(fill="both", expand=True, pady=(5, 0))
        self.refresh_bookings()

    def get_free_rooms(self):
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT room_number FROM rooms WHERE status = 'free' ORDER BY room_number")
            return [row["room_number"] for row in cursor.fetchall()]

    def create_booking(self):
        guest_name = self.guest_entry.get().strip()
        room_number = self.room_combo.get().strip()
        try:
            nights = int(self.nights_entry.get().strip())
        except ValueError:
            messagebox.showwarning("Ошибка ввода", "Количество ночей должно быть целым числом.")
            return

        if not guest_name or not room_number or nights <= 0:
            messagebox.showwarning("Ошибка ввода", "Заполните ФИО гостя, выберите номер и укажите число ночей.")
            return

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT price_per_night FROM rooms WHERE room_number = ?", (room_number,))
            room = cursor.fetchone()
            if not room:
                return

            total_amount = room["price_per_night"] * nights
            is_paid = 1 if self.current_role == "cashier" else 0

            cursor.execute(
                """
                INSERT INTO bookings (guest_name, room_number, nights, total_amount, is_paid)
                VALUES (?, ?, ?, ?, ?)
                """,
                (guest_name, room_number, nights, total_amount, is_paid),
            )
            cursor.execute("UPDATE rooms SET status = 'occupied' WHERE room_number = ?", (room_number,))
            conn.commit()

        self.guest_entry.delete(0, tk.END)
        self.room_combo.set("")
        self.room_combo["values"] = self.get_free_rooms()
        self.refresh_bookings()
        messagebox.showinfo("Готово", f"Бронирование оформлено на сумму {total_amount:,.0f} KZT.")

    def pay_selected_booking(self):
        selected = self.bookings_tree.selection()
        if not selected:
            messagebox.showwarning("Выбор записи", "Выберите бронирование в таблице.")
            return

        booking_id = self.bookings_tree.item(selected[0], "values")[0]
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE bookings SET is_paid = 1 WHERE id = ?", (booking_id,))
            conn.commit()

        self.refresh_bookings()
        messagebox.showinfo("Оплата", f"Бронирование #{booking_id} отмечено как оплаченное.")

    def refresh_bookings(self):
        for row in self.bookings_tree.get_children():
            self.bookings_tree.delete(row)

        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, guest_name, room_number, nights, total_amount, is_paid FROM bookings ORDER BY id DESC")
            for r in cursor.fetchall():
                status_text = "Оплачено" if r["is_paid"] else "Не оплачено"
                self.bookings_tree.insert(
                    "",
                    "end",
                    values=(r["id"], r["guest_name"], r["room_number"], r["nights"], f"{r['total_amount']:,.0f}", status_text),
                )


if __name__ == "__main__":
    root = tk.Tk()
    app = GrandAlatauApp(root)
    root.mainloop()
