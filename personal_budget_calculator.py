"""Personal Budget Calculator - offline Tkinter + SQLite application."""
import csv
import calendar
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

DB = Path(__file__).with_name('budget.db')
CATEGORIES = ('Housing', 'Food', 'Transport', 'Utilities', 'Shopping', 'Health', 'Education', 'Entertainment', 'Other')
COLORS = ('#2563eb','#059669','#d97706','#7c3aed','#db2777','#0891b2','#ea580c','#64748b','#475569')

def cents(value):
    try:
        amount = Decimal(value.strip())
        if not amount.is_finite() or amount <= 0:
            raise ValueError('Amount must be greater than zero.')
        return int((amount * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError('Enter a valid positive amount.') from exc

def money(value, symbol='$'):
    sign = '-' if value < 0 else ''
    return f'{sign}{symbol}{abs(value)/100:,.2f}'

class BudgetApp:
    def __init__(self, root):
        self.root = root
        root.title('Personal Budget Calculator')
        root.geometry('1120x740')
        root.minsize(860, 600)
        self.conn = sqlite3.connect(DB)
        self.conn.execute('PRAGMA foreign_keys=ON')
        self.conn.executescript('''
          CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tx_date TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('Income','Expense')),
            category TEXT NOT NULL, description TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>0));
          CREATE TABLE IF NOT EXISTS budgets (
            month TEXT NOT NULL, category TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount>=0),
            PRIMARY KEY(month, category));
          CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        ''')
        self.conn.commit()
        self.month = tk.StringVar(value=date.today().strftime('%Y-%m'))
        self.currency = tk.StringVar(value=self.get_setting('currency', '$'))
        self.goal = tk.StringVar(value=self.get_setting('goal', '500'))
        self.status = tk.StringVar(value='Ready. All information stays on your computer.')
        self.setup_styles()
        self.build()
        self.refresh()
        root.protocol('WM_DELETE_WINDOW', self.close)

    def get_setting(self, key, default):
        row = self.conn.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return row[0] if row else default

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TFrame', background='#f3f6fb')
        style.configure('TLabel', background='#f3f6fb', foreground='#15243c', font=('Arial', 10))
        style.configure('Title.TLabel', font=('Arial', 21, 'bold'))
        style.configure('Sub.TLabel', foreground='#64748b')
        style.configure('TButton', padding=(12, 8), font=('Arial', 10, 'bold'))
        style.configure('Treeview', rowheight=28, font=('Arial', 10))
        style.configure('Treeview.Heading', font=('Arial', 10, 'bold'))
        style.configure('TNotebook', background='#f3f6fb')
        style.configure('TNotebook.Tab', padding=(15, 9))

    def build(self):
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill='both', expand=True)
        top = ttk.Frame(outer)
        top.pack(fill='x', pady=(0, 12))
        ttk.Label(top, text='Personal Budget Calculator', style='Title.TLabel').pack(side='left')
        ttk.Label(top, text='Month (YYYY-MM):').pack(side='left', padx=(35, 6))
        ttk.Entry(top, textvariable=self.month, width=10).pack(side='left')
        ttk.Button(top, text='Load Month', command=self.refresh).pack(side='left', padx=8)
        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill='both', expand=True)
        self.dashboard = ttk.Frame(self.tabs, padding=14)
        self.transactions = ttk.Frame(self.tabs, padding=14)
        self.budgets = ttk.Frame(self.tabs, padding=14)
        self.settings = ttk.Frame(self.tabs, padding=14)
        for page, name in [(self.dashboard,'Dashboard'),(self.transactions,'Transactions'),(self.budgets,'Budgets'),(self.settings,'Settings & Export')]:
            self.tabs.add(page, text=name)
        self.build_dashboard()
        self.build_transactions()
        self.build_budgets()
        self.build_settings()
        ttk.Label(outer, textvariable=self.status, style='Sub.TLabel').pack(anchor='w', pady=(10,0))

    def build_dashboard(self):
        self.stats = {}
        stats_frame = ttk.Frame(self.dashboard)
        stats_frame.pack(fill='x', pady=(0, 15))
        for index, title in enumerate(('Income', 'Expenses', 'Balance', 'Savings Rate')):
            frame = tk.Frame(stats_frame, bg='#ffffff', highlightbackground='#dce5f0', highlightthickness=1)
            frame.grid(row=0, column=index, padx=5, sticky='ew')
            stats_frame.columnconfigure(index, weight=1)
            tk.Label(frame, text=title, bg='#ffffff', fg='#64748b', font=('Arial', 11)).pack(anchor='w', padx=15, pady=(12,2))
            lbl = tk.Label(frame, text='—', bg='#ffffff', fg='#0f172a', font=('Arial', 19, 'bold'))
            lbl.pack(anchor='w', padx=15, pady=(0,13))
            self.stats[title] = lbl
        middle = ttk.Frame(self.dashboard)
        middle.pack(fill='both', expand=True)
        left = ttk.LabelFrame(middle, text='Expense Breakdown', padding=10)
        left.pack(side='left', fill='both', expand=True, padx=(0,7))
        self.chart = tk.Canvas(left, bg='white', highlightthickness=0, height=280)
        self.chart.pack(fill='both', expand=True)
        right = ttk.LabelFrame(middle, text='Budget & Savings Insights', padding=14)
        right.pack(side='left', fill='both', expand=True, padx=(7,0))
        self.insight = tk.Text(right, height=16, wrap='word', font=('Arial', 11), bg='white', relief='flat', padx=12, pady=12)
        self.insight.pack(fill='both', expand=True)
        self.insight.configure(state='disabled')
        ttk.Button(self.dashboard, text='Add a Transaction', command=lambda: self.tabs.select(self.transactions)).pack(anchor='e', pady=12)

    def build_transactions(self):
        form = ttk.LabelFrame(self.transactions, text='Add Income or Expense', padding=10)
        form.pack(fill='x')
        self.tx_kind = tk.StringVar(value='Expense')
        self.tx_date = tk.StringVar(value=date.today().isoformat())
        self.tx_category = tk.StringVar(value=CATEGORIES[0])
        self.tx_description = tk.StringVar()
        self.tx_amount = tk.StringVar()
        fields = [('Type', ttk.Combobox, self.tx_kind, ('Expense','Income')),
                  ('Date (YYYY-MM-DD)', ttk.Entry, self.tx_date, None),
                  ('Category', ttk.Combobox, self.tx_category, CATEGORIES + ('Salary','Freelance','Business')),
                  ('Description', ttk.Entry, self.tx_description, None),
                  ('Amount', ttk.Entry, self.tx_amount, None)]
        for i, (label, cls, var, choices) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=0, column=i, sticky='w', padx=4)
            widget = cls(form, textvariable=var, width=18, **({'values':choices, 'state':'readonly'} if choices else {}))
            widget.grid(row=1, column=i, padx=4, pady=5, sticky='ew')
            form.columnconfigure(i, weight=1)
        ttk.Button(form, text='Save Transaction', command=self.add_transaction).grid(row=2, column=0, columnspan=5, sticky='e', pady=7)
        bar = ttk.Frame(self.transactions)
        bar.pack(fill='x', pady=(15,5))
        ttk.Label(bar, text='Transactions for selected month').pack(side='left')
        ttk.Button(bar, text='Delete Selected', command=self.delete_transaction).pack(side='right')
        cols = ('ID','Date','Type','Category','Description','Amount')
        self.tree = ttk.Treeview(self.transactions, columns=cols, show='headings', selectmode='browse')
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=85 if col in ('ID','Date','Type') else 160, anchor='w')
        self.tree.column('ID', width=50)
        self.tree.pack(fill='both', expand=True)

    def build_budgets(self):
        form = ttk.LabelFrame(self.budgets, text='Set Monthly Category Budget', padding=12)
        form.pack(fill='x')
        self.budget_category = tk.StringVar(value=CATEGORIES[0])
        self.budget_amount = tk.StringVar()
        ttk.Label(form, text='Category').grid(row=0,column=0,padx=5)
        ttk.Combobox(form, textvariable=self.budget_category, values=CATEGORIES, state='readonly', width=20).grid(row=0,column=1,padx=5)
        ttk.Label(form, text='Monthly limit').grid(row=0,column=2,padx=5)
        ttk.Entry(form, textvariable=self.budget_amount, width=16).grid(row=0,column=3,padx=5)
        ttk.Button(form, text='Save Budget', command=self.save_budget).grid(row=0,column=4,padx=5)
        ttk.Label(self.budgets, text='Category budgets and actual spending', font=('Arial',12,'bold')).pack(anchor='w', pady=(18,7))
        cols = ('Category','Budget','Spent','Remaining','Status')
        self.budget_tree = ttk.Treeview(self.budgets, columns=cols, show='headings')
        for col in cols:
            self.budget_tree.heading(col,text=col)
            self.budget_tree.column(col,width=150)
        self.budget_tree.pack(fill='both', expand=True)

    def build_settings(self):
        panel = ttk.LabelFrame(self.settings, text='Preferences', padding=18)
        panel.pack(fill='x')
        ttk.Label(panel, text='Currency symbol (display only):').grid(row=0,column=0,sticky='w',pady=8)
        ttk.Combobox(panel, textvariable=self.currency, values=('$','€','£','RM ','৳','₹'),width=12).grid(row=0,column=1,padx=10)
        ttk.Label(panel, text='Monthly savings goal:').grid(row=1,column=0,sticky='w',pady=8)
        ttk.Entry(panel,textvariable=self.goal,width=16).grid(row=1,column=1,padx=10)
        ttk.Button(panel,text='Save Preferences',command=self.save_settings).grid(row=2,column=0,columnspan=2,pady=12)
        ttk.Label(self.settings,text='Note: Currency selection changes the symbol only; it does not convert amounts.',style='Sub.TLabel').pack(anchor='w',pady=10)
        ttk.Button(self.settings,text='Export Selected Month to CSV',command=self.export_csv).pack(anchor='w',pady=12)
        ttk.Label(self.settings,text=f'Local database: {DB}',style='Sub.TLabel').pack(anchor='w',pady=10)

    def valid_month(self):
        value = self.month.get().strip()
        try:
            year, month = map(int, value.split('-'))
            if len(value)!=7 or not 1<=month<=12 or not 1<=year<=9999:
                raise ValueError()
        except ValueError:
            raise ValueError('Month must be YYYY-MM, for example 2026-11.')
        return value

    def add_transaction(self):
        try:
            dt = date.fromisoformat(self.tx_date.get().strip()).isoformat()
            amount = cents(self.tx_amount.get())
            desc = self.tx_description.get().strip()
            if not desc:
                raise ValueError('Please enter a description.')
            if len(desc)>300:
                raise ValueError('Description is too long.')
            kind = self.tx_kind.get()
            if kind not in ('Income','Expense'):
                raise ValueError('Invalid transaction type.')
            category = self.tx_category.get().strip()
            if not category:
                raise ValueError('Choose a category.')
            with self.conn:
                self.conn.execute('INSERT INTO transactions(tx_date,kind,category,description,amount) VALUES (?,?,?,?,?)', (dt,kind,category,desc,amount))
            self.tx_description.set('')
            self.tx_amount.set('')
            self.month.set(dt[:7])
            self.refresh()
            self.status.set('Transaction saved successfully.')
        except ValueError as exc:
            messagebox.showerror('Invalid transaction',str(exc))

    def delete_transaction(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo('Select a row','Choose a transaction first.')
            return
        if messagebox.askyesno('Confirm deletion','Permanently delete the selected transaction?'):
            tx_id = self.tree.item(selected[0],'values')[0]
            with self.conn:
                self.conn.execute('DELETE FROM transactions WHERE id=?',(tx_id,))
            self.refresh()

    def save_budget(self):
        try:
            month = self.valid_month()
            amount = cents(self.budget_amount.get())
            with self.conn:
                self.conn.execute('INSERT INTO budgets(month,category,amount) VALUES (?,?,?) ON CONFLICT(month,category) DO UPDATE SET amount=excluded.amount', (month,self.budget_category.get(),amount))
            self.refresh()
            self.status.set('Budget saved.')
        except ValueError as exc:
            messagebox.showerror('Invalid budget',str(exc))

    def save_settings(self):
        try:
            goal = cents(self.goal.get())
            with self.conn:
                self.conn.executemany('INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', [('currency',self.currency.get()),('goal',str(Decimal(goal)/100))])
            self.refresh()
            self.status.set('Preferences saved.')
        except ValueError as exc:
            messagebox.showerror('Invalid savings goal',str(exc))

    def refresh(self):
        try:
            month = self.valid_month()
        except ValueError as exc:
            messagebox.showerror('Invalid month',str(exc))
            return
        rows = self.conn.execute('SELECT id,tx_date,kind,category,description,amount FROM transactions WHERE substr(tx_date,1,7)=? ORDER BY tx_date DESC,id DESC',(month,)).fetchall()
        income = sum(r[5] for r in rows if r[2]=='Income')
        expense = sum(r[5] for r in rows if r[2]=='Expense')
        balance = income-expense
        symbol = self.currency.get()
        for key, value in [('Income',money(income,symbol)),('Expenses',money(expense,symbol)),('Balance',money(balance,symbol)),('Savings Rate',f'{balance/income*100:.1f}%' if income else 'N/A')]:
            self.stats[key].configure(text=value,fg='#dc2626' if key=='Balance' and balance<0 else '#0f172a')
        for item in self.tree.get_children(): self.tree.delete(item)
        for r in rows:
            self.tree.insert('', 'end', values=(*r[:5], ('+' if r[2]=='Income' else '-')+money(r[5],symbol)))
        spending = {}
        for r in rows:
            if r[2]=='Expense': spending[r[3]]=spending.get(r[3],0)+r[5]
        for item in self.budget_tree.get_children(): self.budget_tree.delete(item)
        budgets = dict(self.conn.execute('SELECT category,amount FROM budgets WHERE month=?',(month,)).fetchall())
        for cat in sorted(set(budgets)|set(spending)):
            limit = budgets.get(cat)
            spent = spending.get(cat,0)
            remaining = limit-spent if limit is not None else None
            self.budget_tree.insert('','end',values=(cat,money(limit,symbol) if limit is not None else 'Not set',money(spent,symbol),money(remaining,symbol) if remaining is not None else '—','Over budget' if remaining is not None and remaining<0 else 'On track' if limit is not None else 'No limit'))
        self.draw_chart(spending,symbol)
        goal = cents(self.goal.get()) if self.goal.get().strip() else 0
        needs = sum(v for k,v in spending.items() if k in ('Housing','Food','Transport','Utilities','Health'))
        wants = expense-needs
        lines = [f'Month: {month}', '',f'Income: {money(income,symbol)}',f'Expenses: {money(expense,symbol)}',f'Remaining: {money(balance,symbol)}','', '50 / 30 / 20 guideline:',f'Needs: {money(needs,symbol)}  (target ≤ {money(income*50//100,symbol)})',f'Wants: {money(wants,symbol)}  (target ≤ {money(income*30//100,symbol)})',f'Savings / balance: {money(balance,symbol)}  (target ≥ {money(income*20//100,symbol)})','',f'Savings goal: {money(goal,symbol)}', 'Goal reached!' if balance>=goal else f'Gap to goal: {money(goal-balance,symbol)}', '', 'Note: This guideline is illustrative. Adjust categories and targets to your needs.']
        self.insight.configure(state='normal')
        self.insight.delete('1.0','end')
        self.insight.insert('1.0','\n'.join(lines))
        self.insight.configure(state='disabled')
        self.status.set(f'Showing {len(rows)} transactions for {month}.')

    def draw_chart(self, spending, symbol):
        canvas=self.chart
        canvas.delete('all')
        width=max(canvas.winfo_width(),450)
        total=sum(spending.values())
        if not total:
            canvas.create_text(width//2,120,text='No expenses for this month',font=('Arial',13),fill='#64748b')
            return
        x0,y0,x1,y1=28,30,220,222
        start=90
        for i,(category,amount) in enumerate(sorted(spending.items(),key=lambda kv:-kv[1])):
            extent=amount/total*360
            color=COLORS[i%len(COLORS)]
            canvas.create_arc(x0,y0,x1,y1,start=start,extent=extent,fill=color,outline='white',width=2)
            start+=extent
            y=35+i*25
            canvas.create_rectangle(250,y,262,y+12,fill=color,outline='')
            canvas.create_text(270,y+6,text=f'{category}: {money(amount,symbol)} ({amount/total*100:.1f}%)',anchor='w',font=('Arial',9),fill='#334155')
        canvas.create_text(124,254,text=f'Total: {money(total,symbol)}',font=('Arial',12,'bold'),fill='#0f172a')

    def export_csv(self):
        try: month=self.valid_month()
        except ValueError as exc:
            messagebox.showerror('Invalid month',str(exc));return
        path=filedialog.asksaveasfilename(title='Export transactions',defaultextension='.csv',initialfile=f'budget_{month}.csv',filetypes=[('CSV files','*.csv')])
        if not path:return
        rows=self.conn.execute('SELECT tx_date,kind,category,description,amount FROM transactions WHERE substr(tx_date,1,7)=? ORDER BY tx_date,id',(month,)).fetchall()
        try:
            with open(path,'w',newline='',encoding='utf-8-sig') as file:
                writer=csv.writer(file)
                writer.writerow(['Date','Type','Category','Description','Amount'])
                for d,k,c,desc,amount in rows:
                    # Prevent spreadsheet formula injection in user-controlled fields.
                    safe=lambda v: "'"+v if v.lstrip().startswith(('=','+','-','@')) else v
                    writer.writerow([d,k,safe(c),safe(desc),f'{amount/100:.2f}'])
            self.status.set(f'Exported {len(rows)} transactions.')
            messagebox.showinfo('Export complete',f'Saved {len(rows)} transactions to:\n{path}')
        except OSError as exc:
            messagebox.showerror('Export failed',str(exc))

    def close(self):
        self.conn.close()
        self.root.destroy()

if __name__=='__main__':
    root=tk.Tk()
    app=BudgetApp(root)
    root.mainloop()
