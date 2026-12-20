"""High-contrast NULL Studio theme. UI only; no render or data changes."""
from tkinter import ttk

BG = '#101620'
PANEL = '#1C2838'
FG = '#F2F6FC'
MUTED = '#B4C3D5'
ACC = '#67E8C6'
FIELD = '#243348'
ROW = '#182331'
ROW_ALT = '#202E40'
BORDER = '#52677E'
HOVER = '#32465F'
SELECT = '#11685D'
SELECT_FG = '#FFFFFF'
DISABLED = '#A8B8CC'
DISABLED_BG = '#263241'

def apply_theme(root):
    """Use clam with explicit rules for Windows Tk state-specific defaults."""
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=PANEL, foreground=FG, fieldbackground=FIELD,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    font=('Segoe UI', 10), selectbackground=SELECT,
                    selectforeground=SELECT_FG, troughcolor=BG)
    style.configure('TFrame', background=BG)
    style.configure('TLabel', background=BG, foreground=FG)
    style.configure('TLabelframe', background=BG, bordercolor=BORDER)
    style.configure('TLabelframe.Label', background=BG, foreground=FG)
    style.configure('TPanedwindow', background=BG)
    style.configure('TButton', background=PANEL, foreground=FG, bordercolor=BORDER,
                    lightcolor=PANEL, darkcolor=PANEL, padding=(10, 8),
                    focuscolor=ACC)
    style.map('TButton', background=[('disabled', DISABLED_BG), ('pressed', SELECT), ('active', HOVER)],
              foreground=[('disabled', DISABLED), ('!disabled', FG)],
              bordercolor=[('focus', ACC), ('active', ACC)])
    style.configure('Accent.TButton', background=SELECT, foreground=SELECT_FG,
                    bordercolor=ACC, lightcolor=SELECT, darkcolor=SELECT, padding=(10, 8))
    style.map('Accent.TButton', background=[('disabled', DISABLED_BG), ('pressed', '#0D5149'), ('active', '#167D6E')],
              foreground=[('disabled', DISABLED), ('!disabled', SELECT_FG)])
    for name in ('TEntry', 'TCombobox', 'TSpinbox'):
        style.configure(name, fieldbackground=FIELD, background=PANEL, foreground=FG,
                        insertcolor=FG, arrowcolor=FG, bordercolor=BORDER,
                        lightcolor=PANEL, darkcolor=PANEL, padding=4,
                        selectbackground=SELECT, selectforeground=SELECT_FG)
        style.map(name,
                  fieldbackground=[('disabled', DISABLED_BG), ('readonly', FIELD), ('!disabled', FIELD)],
                  foreground=[('disabled', DISABLED), ('readonly', FG), ('!disabled', FG)],
                  background=[('disabled', DISABLED_BG), ('active', HOVER), ('readonly', PANEL)],
                  arrowcolor=[('disabled', DISABLED), ('!disabled', FG)],
                  bordercolor=[('focus', ACC), ('active', ACC)],
                  selectbackground=[('!disabled', SELECT)],
                  selectforeground=[('!disabled', SELECT_FG)])
    # Combobox popdown is a classic Tk Listbox, not a ttk widget.
    for key, value in {
        'background': FIELD, 'foreground': FG, 'selectBackground': SELECT,
        'selectForeground': SELECT_FG, 'font': 'TkDefaultFont',
        'highlightBackground': BORDER, 'highlightColor': ACC,
    }.items():
        root.option_add('*TCombobox*Listbox.' + key, value, 80)
    for key, value in {'background': PANEL, 'foreground': FG,
                       'selectBackground': SELECT, 'selectForeground': SELECT_FG,
                       'insertBackground': FG}.items():
        root.option_add('*Listbox.' + key, value, 80) if key != 'insertBackground' else None
        root.option_add('*Text.' + key, value, 80)
    root.option_add('*Toplevel.background', BG, 80)
    style.configure('TNotebook', background=BG, bordercolor=BORDER, tabmargins=(0, 0, 0, 4))
    style.configure('TNotebook.Tab', background=PANEL, foreground=MUTED, padding=(14, 9),
                    bordercolor=BORDER, lightcolor=PANEL, darkcolor=PANEL)
    style.map('TNotebook.Tab', background=[('selected', SELECT), ('active', HOVER), ('!selected', PANEL)],
              foreground=[('selected', SELECT_FG), ('active', FG), ('!selected', MUTED)],
              lightcolor=[('selected', SELECT)], darkcolor=[('selected', SELECT)])
    style.configure('Treeview', background=ROW, fieldbackground=ROW, foreground=FG,
                    bordercolor=BORDER, lightcolor=ROW, darkcolor=ROW, rowheight=29)
    # Explicit maps replace inherited theme state rules. Selection remains visible on focus loss.
    style.map('Treeview', background=[('selected', SELECT)],
              foreground=[('selected', SELECT_FG)])
    style.configure('Treeview.Heading', background=FIELD, foreground=FG,
                    relief='flat', padding=(7, 8), font=('Segoe UI', 10, 'bold'),
                    bordercolor=BORDER, lightcolor=FIELD, darkcolor=FIELD)
    style.map('Treeview.Heading', background=[('pressed', SELECT), ('active', HOVER)],
              foreground=[('!disabled', FG)])
    for name in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        style.configure(name, background=BORDER, troughcolor=BG, arrowcolor=FG,
                        bordercolor=BG, lightcolor=BORDER, darkcolor=BORDER)
        style.map(name, background=[('active', HOVER), ('pressed', SELECT)])
    style.configure('Horizontal.TProgressbar', background=ACC, troughcolor=PANEL,
                    bordercolor=BORDER, lightcolor=ACC, darkcolor=ACC)
    return style

def stripe_tree(tree):
    tree.tag_configure('even', background=ROW, foreground=FG)
    tree.tag_configure('odd', background=ROW_ALT, foreground=FG)
