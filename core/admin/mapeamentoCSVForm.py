from django import forms


# ==========================================
# UTILITÁRIOS DE CSV E SANITIZAÇÃO
# ==========================================
def safe_int(val):
    """Converte valor para inteiro de forma segura ou retorna None."""
    if not val:
        return None
    try:
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return None


def sanitizar_celula_csv(valor):
    """Evita execução acidental de fórmulas ao processar strings."""
    texto = str(valor or '')
    if texto.startswith(('=', '+', '-', '@')):
        return f"'{texto}"
    return texto


class MapeamentoCSVForm(forms.Form):
    CAMPOS_MODEL = [
        ('mp_numero', 'Número da MP (mp_numero)'),
        ('ano_mp', 'Ano da MP (ano_mp)'),
        ('link_mp', 'Link da MP (link_mp)'),
        ('numero_emenda', 'Número da Emenda (numero_emenda)'),
        ('link_emenda', 'Link da Emenda (link_emenda)'),
        ('mp_ementa', 'Ementa da MP (mp_ementa)'),
        ('mp_corpo', 'Corpo da MP (mp_corpo)'),
        ('mp_motivacao', 'Motivação da MP (mp_motivacao)'),
        ('classificacao', 'Classificação/Rótulo (classificacao)'),
        ('tamanho_char', 'Tamanho em Caracteres (tamanho_char)'),
        ('tamanho_rotulo', 'Tamanho Rótulo [P/M/G] (tamanho_rotulo)'),
    ]

    arquivo_csv = forms.FileField(
        label="Arquivo CSV",
        help_text="Selecione o arquivo CSV com codificação UTF-8."
    )
    delimitador = forms.ChoiceField(
        choices=[(';', 'Ponto e vírgula (;)'), (',', 'Vírgula (,)'), ('\t', 'Tabulação (\t)')],
        initial=';',
        label="Delimitador do CSV"
    )

    def __init__(self, *args, cabecalhos=None, **kwargs):
        super().__init__(*args, **kwargs)
        if cabecalhos:
            choices_colunas = [('', '-- Ignorar Campo --')] + [(col, col) for col in cabecalhos]
            
            for campo_nome, campo_label in self.CAMPOS_MODEL:
                def_val = next((col for col in cabecalhos if col.strip().lower() == campo_nome.lower()), '')
                self.fields[f'map_{campo_nome}'] = forms.ChoiceField(
                    choices=choices_colunas,
                    required=False,
                    initial=def_val,
                    label=f"Mapear: {campo_label}"
                )