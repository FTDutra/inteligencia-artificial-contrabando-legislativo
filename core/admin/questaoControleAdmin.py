import csv
import importlib
import io
from pathlib import Path

from django.conf import settings
from django.contrib import admin, messages
from django.db import connection
from django.shortcuts import redirect, render
from django.urls import path

from core.admin.mapeamentoCSVForm import (
    MapeamentoCSVForm,
    safe_int,
    sanitizar_celula_csv,
)
from core.admin.respostaAuditorInline import RespostaAuditorInline

from ..models import QuestaoControle


@admin.register(QuestaoControle)
class QuestaoControleAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'mp_numero',
        'ano_mp',
        'numero_emenda',
        'classificacao',
        'tamanho_rotulo',
        'tamanho_char',
        'criado_em',
    )
    list_filter = ('tamanho_rotulo', 'classificacao', 'ano_mp')
    search_fields = (
        'mp_numero',
        'numero_emenda',
        'mp_ementa',
        'mp_corpo',
        'mp_motivacao',
        'classificacao',
    )
    ordering = ('id',)
    list_per_page = 25
    inlines = [RespostaAuditorInline]

    # change_list_template = "admin/questaocontrole_changelist.html"
    change_list_template = "admin/core/questaocontrole_changelist.html"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                'importar-csv/',
                self.admin_site.admin_view(self.importar_csv_view),
                name='questaocontrole_importar_csv',
            ),
            path(
                'carregar-seed/',
                self.admin_site.admin_view(self.carregar_seed_view),
                name='core_questaocontrole_carregar_seed',
            ),
            path(
                'limpar-tudo/',
                self.admin_site.admin_view(self.limpar_tudo_view),
                name='core_questaocontrole_limpar_tudo',
            ),
        ]
        return custom_urls + urls

    def _executar_db_seed(self):
        """
        Tenta executar uma função conhecida em `db_seed` (se existir como módulo/pacote);
        caso contrário, executa `seed_parcial.sql` na raiz do projeto.
        """
        try:
            modulo_seed = importlib.import_module('db_seed')
            for nome_funcao in ('rodar_seed', 'carregar_seed', 'run', 'main'):
                fn = getattr(modulo_seed, nome_funcao, None)
                if callable(fn):
                    fn()
                    return "Seed executado via módulo db_seed."
        except ModuleNotFoundError:
            pass

        sql_path = Path(settings.BASE_DIR) / 'seed_parcial.sql'
        if not sql_path.exists():
            raise FileNotFoundError(
                f"Nem o módulo 'db_seed' nem o arquivo '{sql_path}' foram encontrados."
            )

        sql_script = sql_path.read_text(encoding='utf-8')
        with connection.cursor() as cursor:
            cursor.executescript(sql_script)

        return f"Seed carregado a partir de {sql_path.name}."

    def carregar_seed_view(self, request):
        """Carrega registros diretamente do db_seed / seed_parcial.sql."""
        opts = self.model._meta
        changelist_url = f'admin:{opts.app_label}_{opts.model_name}_changelist'

        try:
            antes = QuestaoControle.objects.count()
            resumo = self._executar_db_seed()
            depois = QuestaoControle.objects.count()
            self.message_user(
                request,
                f"{resumo} Total de Questões Controle: {antes} -> {depois}.",
                level=messages.SUCCESS,
            )
        except Exception as exc:
            self.message_user(
                request,
                f"Erro ao carregar seed: {exc}",
                level=messages.ERROR,
            )

        return redirect(changelist_url)

    def limpar_tudo_view(self, request):
        """Exige confirmação em POST antes de remover todas as Questões Controle."""
        opts = self.model._meta
        changelist_url = f'admin:{opts.app_label}_{opts.model_name}_changelist'
        total = QuestaoControle.objects.count()

        if request.method == 'POST' and request.POST.get('confirmar_exclusao') == 'sim':
            removidos, _ = QuestaoControle.objects.all().delete()
            self.message_user(
                request,
                f"Exclusão concluída: {removidos} registros removidos.",
                level=messages.WARNING,
            )
            return redirect(changelist_url)

        context = {
            **self.admin_site.each_context(request),
            'title': 'Confirmar exclusão de todas as Questões Controle',
            'total_registros': total,
            'opts': opts,
        }
        return render(request, 'admin/questaocontrole_confirmar_limpar.html', context)

    def importar_csv_view(self, request):
        cabecalhos = None

        if request.method == 'POST':
            if 'carregar_cabecalhos' in request.POST:
                csv_file = request.FILES.get('arquivo_csv')
                delimitador = request.POST.get('delimitador', ';')

                if not csv_file or not csv_file.name.endswith('.csv'):
                    self.message_user(
                        request,
                        "Por favor, envie um arquivo com extensão .csv",
                        level=messages.ERROR,
                    )
                    return redirect('admin:core_questaocontrole_importar_csv')

                decoded_file = csv_file.read().decode('utf-8-sig')
                request.session['csv_data_raw'] = decoded_file
                request.session['csv_delimitador'] = delimitador

                reader = csv.reader(io.StringIO(decoded_file), delimiter=delimitador)
                cabecalhos = next(reader, [])
                request.session['csv_cabecalhos'] = cabecalhos
                form = MapeamentoCSVForm(cabecalhos=cabecalhos)

            elif 'processar_importacao' in request.POST:
                decoded_file = request.session.get('csv_data_raw')
                delimitador = request.session.get('csv_delimitador', ';')

                if not decoded_file:
                    self.message_user(
                        request,
                        "Sessão de importação expirada. Envie o arquivo novamente.",
                        level=messages.ERROR,
                    )
                    return redirect('admin:core_questaocontrole_importar_csv')

                reader = csv.DictReader(io.StringIO(decoded_file), delimiter=delimitador)
                importados, erros = 0, 0

                mapa_campos = {
                    'mp_numero': request.POST.get('map_mp_numero'),
                    'ano_mp': request.POST.get('map_ano_mp'),
                    'link_mp': request.POST.get('map_link_mp'),
                    'numero_emenda': request.POST.get('map_numero_emenda'),
                    'link_emenda': request.POST.get('map_link_emenda'),
                    'mp_ementa': request.POST.get('map_mp_ementa'),
                    'mp_corpo': request.POST.get('map_mp_corpo'),
                    'mp_motivacao': request.POST.get('map_mp_motivacao'),
                    'classificacao': request.POST.get('map_classificacao'),
                    'tamanho_char': request.POST.get('map_tamanho_char'),
                    'tamanho_rotulo': request.POST.get('map_tamanho_rotulo'),
                }

                def get_val(row, field_key):
                    col = mapa_campos.get(field_key)
                    val = row.get(col, '').strip() if col else ''
                    return sanitizar_celula_csv(val)

                objetos_para_criar = []
                for linha in reader:
                    try:
                        val_rotulo = get_val(linha, 'tamanho_rotulo').upper() or None
                        if val_rotulo not in ['P', 'M', 'G']:
                            val_rotulo = None

                        obj = QuestaoControle(
                            mp_numero=get_val(linha, 'mp_numero'),
                            ano_mp=safe_int(get_val(linha, 'ano_mp')),
                            link_mp=get_val(linha, 'link_mp') or None,
                            numero_emenda=get_val(linha, 'numero_emenda') or None,
                            link_emenda=get_val(linha, 'link_emenda') or None,
                            mp_ementa=get_val(linha, 'mp_ementa'),
                            mp_corpo=get_val(linha, 'mp_corpo'),
                            mp_motivacao=get_val(linha, 'mp_motivacao') or None,
                            classificacao=get_val(linha, 'classificacao'),
                            tamanho_char=safe_int(get_val(linha, 'tamanho_char')),
                            tamanho_rotulo=val_rotulo,
                        )
                        objetos_para_criar.append(obj)
                        importados += 1
                    except Exception:
                        erros += 1

                if objetos_para_criar:
                    QuestaoControle.objects.bulk_create(objetos_para_criar)
                    self.message_user(
                        request,
                        f"{importados} registros importados com sucesso! ({erros} erros)",
                        level=messages.SUCCESS,
                    )

                request.session.pop('csv_data_raw', None)
                request.session.pop('csv_delimitador', None)
                request.session.pop('csv_cabecalhos', None)

                opts = self.model._meta
                return redirect(f'admin:{opts.app_label}_{opts.model_name}_changelist')

        else:
            cabecalhos = request.session.get('csv_cabecalhos')
            form = MapeamentoCSVForm(cabecalhos=cabecalhos)

        context = {
            **self.admin_site.each_context(request),
            'title': 'Importar Questões de Controle via CSV',
            'form': form,
            'cabecalhos': cabecalhos,
            'opts': self.model._meta,
        }
        return render(request, 'admin/importar_csv_mapeamento.html', context)