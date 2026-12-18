"""Configurações do bot honda_treinamento, no estilo do Spring Boot.

Responsabilidade: reunir em um único objeto imutável (Configuracoes) tudo o que o bot precisa
saber para rodar: URL do portal, credenciais, navegador, tempos e textos das páginas.

Precedência (o primeiro vence):
  1. variáveis de ambiente (as reais e depois as do arquivo .env)
  2. recursos/application-<APP_ENV>.yml (perfil: dev ou prod)
  3. recursos/application.yml (comum a todos os perfis)

Qualquer chave do YAML pode ser sobrescrita por uma variável de ambiente com o caminho da chave
em maiúsculas, separado por "_" (navegador.headless -> NAVEGADOR_HEADLESS). O valor é convertido
para o tipo do valor do YAML. É o mesmo mecanismo do "relaxed binding" do Spring Boot.

Valores que vêm somente do ambiente (nunca do YAML), em qualquer APP_ENV:
  HONDA_PORTAL_URL                configuração comum (.env em dev, ambiente da tarefa em prod)
  HONDA_USERNAME, HONDA_PASSWORD  credenciais (.env em dev, cofre de segredos em prod)

Para incluir uma configuração: coloque-a nos YAML, crie o campo na dataclass correspondente e
leia-o em Configuracoes.carregar (ou em ConfiguracoesMomentoMagico.da_arvore). O carregador em
si não muda.

Quem usa: main.py carrega as configurações uma vez e as entrega às interfaces e aos adaptadores.
O domínio e a aplicação não leem configuração: recebem os valores já prontos (como o Gabarito).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito, RespostaValidada
from brasmoto_bots.shared.exceptions import ConfigError

# Path(__file__) é o caminho deste arquivo; .parent é a pasta dele. Assim os YAML são achados
# independentemente da pasta de onde o programa foi chamado.
PASTA_RECURSOS = Path(__file__).resolve().parent / "recursos"
AMBIENTE_PADRAO = "dev"
VARIAVEIS_OBRIGATORIAS = ("HONDA_PORTAL_URL", "HONDA_USERNAME", "HONDA_PASSWORD")

_VERDADEIRO = {"true", "1", "yes", "on"}
_FALSO = {"false", "0", "no", "off"}


def _ler_yaml(caminho: Path) -> dict[str, Any]:
    """Lê um arquivo YAML que deve conter um mapeamento (chave: valor) no nível principal.

    Parâmetros:
        caminho: arquivo a ler.

    Retorna:
        O conteúdo como dicionário (vazio se o arquivo estiver vazio).

    Exceções:
        ConfigError: se o YAML for inválido ou não for um mapeamento.
    """
    try:
        dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        # `from None` esconde a exceção original do YAML no traceback: a mensagem já explica.
        raise ConfigError(f"YAML inválido em {caminho.name}: {exc}") from None
    if not isinstance(dados, dict):
        raise ConfigError(f"{caminho.name} deve conter um mapeamento no nível principal")
    return dados


def mesclar_profundamente(base: dict[str, Any], sobrescrita: dict[str, Any]) -> dict[str, Any]:
    """Mescla dois dicionários aninhados: as chaves de `sobrescrita` vencem e as demais de
    `base` são mantidas (é assim que o perfil sobrescreve só parte do application.yml).

    Parâmetros:
        base: configuração comum.
        sobrescrita: configuração do perfil.

    Retorna:
        Um novo dicionário; as entradas não são alteradas.
    """
    mesclado = dict(base)
    for chave, valor in sobrescrita.items():
        if isinstance(valor, dict) and isinstance(mesclado.get(chave), dict):
            mesclado[chave] = mesclar_profundamente(mesclado[chave], valor)
        else:
            mesclado[chave] = valor
    return mesclado


def _converter(nome: str, texto: str, atual: Any) -> Any:
    """Converte o texto de uma variável de ambiente para o tipo do valor do YAML que ela substitui.

    Parâmetros:
        nome: nome da variável (para a mensagem de erro).
        texto: valor da variável.
        atual: valor do YAML, que define o tipo esperado.

    Retorna:
        bool, int ou str, conforme o tipo de `atual`.

    Exceções:
        ConfigError: se o texto não puder ser convertido.
    """
    # bool é verificado antes de int porque, em Python, bool é subclasse de int.
    if isinstance(atual, bool):
        valor = texto.strip().lower()
        if valor in _VERDADEIRO:
            return True
        if valor in _FALSO:
            return False
        raise ConfigError(f"{nome} deve ser true ou false (recebido {texto!r})")
    if isinstance(atual, int):
        try:
            return int(texto.strip())
        except ValueError:
            raise ConfigError(f"{nome} deve ser um número inteiro (recebido {texto!r})") from None
    return texto


def aplicar_variaveis_de_ambiente(arvore: dict[str, Any], prefixo: str = "") -> dict[str, Any]:
    """Substitui cada valor do YAML para o qual existe uma variável de ambiente com o nome do caminho.

    Parâmetros:
        arvore: configuração lida dos YAML.
        prefixo: caminho já percorrido (uso interno da recursão).

    Retorna:
        Uma nova árvore com as substituições.

    Exceções:
        ConfigError: se o valor de alguma variável não puder ser convertido.
    """
    resultado: dict[str, Any] = {}
    for chave, valor in arvore.items():
        nome = f"{prefixo}_{chave}".upper() if prefixo else chave.upper()
        if isinstance(valor, dict):
            resultado[chave] = aplicar_variaveis_de_ambiente(valor, nome)
        # `:=` (operador walrus) atribui e testa na mesma expressão: veja portal_academia.py.
        elif (texto := os.getenv(nome)) is not None:
            resultado[chave] = _converter(nome, texto, valor)
        else:
            resultado[chave] = valor
    return resultado


def carregar_arvore(ambiente: str) -> dict[str, Any]:
    """Lê application.yml, o perfil do ambiente e as variáveis de ambiente, nessa ordem.

    Parâmetros:
        ambiente: o perfil (dev ou prod).

    Retorna:
        A árvore de configuração final.

    Exceções:
        ConfigError: se o perfil não existir ou algum arquivo for inválido.
    """
    perfil = PASTA_RECURSOS / f"application-{ambiente}.yml"
    if not perfil.is_file():
        disponiveis = sorted(p.stem.removeprefix("application-") for p in PASTA_RECURSOS.glob("application-*.yml"))
        raise ConfigError(f"APP_ENV desconhecido {ambiente!r}. Disponíveis: {', '.join(disponiveis)}")
    arvore = mesclar_profundamente(_ler_yaml(PASTA_RECURSOS / "application.yml"), _ler_yaml(perfil))
    return aplicar_variaveis_de_ambiente(arvore)


def _obter(arvore: dict[str, Any], caminho: str) -> Any:
    """Valor de uma chave pelo caminho com pontos (por exemplo "navegador.headless").

    Parâmetros:
        arvore: configuração final.
        caminho: chaves separadas por ponto.

    Retorna:
        O valor encontrado.

    Exceções:
        ConfigError: se alguma chave do caminho não existir.
    """
    no: Any = arvore
    for parte in caminho.split("."):
        if not isinstance(no, dict) or parte not in no:
            raise ConfigError(f"Configuração '{caminho}' ausente nos arquivos YAML")
        no = no[parte]
    return no


def _textos(arvore: dict[str, Any], caminho: str) -> tuple[str, ...]:
    """Lista de textos não vazios de uma chave do YAML.

    Parâmetros:
        arvore: configuração final.
        caminho: chave que deve conter uma lista.

    Retorna:
        Os textos, sem os vazios.

    Exceções:
        ConfigError: se a chave não existir ou não for uma lista.
    """
    valor = _obter(arvore, caminho) or []
    if not isinstance(valor, list):
        raise ConfigError(f"A configuração '{caminho}' deve ser uma lista")
    return tuple(str(v) for v in valor if str(v).strip())


def _respostas(valor: Any) -> tuple[tuple[str, str], ...]:
    """Converte a lista momento_magico.avaliacao.respostas em pares (pergunta, alternativa).

    Parâmetros:
        valor: o conteúdo da chave no YAML.

    Retorna:
        Os pares, na ordem do YAML.

    Exceções:
        ConfigError: se não for uma lista ou se algum item não tiver pergunta e alternativa.
    """
    caminho = "momento_magico.avaliacao.respostas"
    if not isinstance(valor or [], list):
        raise ConfigError(f"A configuração '{caminho}' deve ser uma lista de pares pergunta/alternativa")
    pares = []
    for item in valor or []:
        if not isinstance(item, dict) or not str(item.get("pergunta") or "").strip() \
                or not str(item.get("alternativa") or "").strip():
            raise ConfigError(f"Cada item de '{caminho}' precisa de pergunta e alternativa")
        pares.append((str(item["pergunta"]).strip(), str(item["alternativa"]).strip()))
    return tuple(pares)


@dataclass(frozen=True)  # dataclass e frozen=True: veja dominio/objetos_de_valor/chassi.py
class ConfiguracoesMomentoMagico:
    """Textos, seletores e tempos das páginas do Momento Mágico (seção momento_magico do YAML).

    Os valores padrão repetem os do application.yml e servem aos testes, que criam a
    configuração direto no código. Em execução, todos os valores vêm do YAML.
    """

    texto_secao_cursos_em_andamento: str = "Cursos em andamento"
    texto_continuar_estudando: str = "Continuar estudando"
    texto_nao_matriculado: str = "Você não está matriculado em nenhum curso"
    texto_link_catalogo: str = "Clique aqui"
    texto_curso: str = "Momento Mágico"
    texto_detalhes: str = "Saiba mais"
    texto_matricular: str = "Matricule-se"
    texto_sem_qr_code: str = "Preencher sem usar QR Code"
    texto_salvar: str = "Salvar"
    texto_acessar_curso: str = "Acessar curso"
    texto_topico_video: str = "Tipo: Recurso"
    texto_avaliacao: str = "Visualização de Conteúdo"
    texto_aviso_tentativa_unica: str = "apenas uma tentativa"
    texto_meu_historico: str = "Meu Histórico"
    seletor_campo_chassi: str = "input[type='text'], textarea"
    seletor_fechar_video: str = ("button:has(i.fa-times), button:has(i.fa-close), "
                                 "a:has(i.fa-times), a:has(i.fa-close)")
    velocidade_video: float = 1.5
    velocidade_video_segunda_tentativa: float = 2.0
    texto_proximo: str = "Próximo"
    titulo_janela_nao_concluido: str = "Atenção"
    texto_nao_janela_nao_concluido: str = "Não"
    texto_sim_janela_nao_concluido: str = "Sim"   # só identifica a janela; nunca é clicado
    tempo_limite_video_ms: int = 600_000  # o _ separa milhares, só para leitura
    espera_registro_video_ms: int = 5_000
    indicadores_video_nao_concluido: tuple[str, ...] = ("Você não assistiu o vídeo até o final",)
    indicadores_video_concluido: tuple[str, ...] = ()   # nenhum validado: o vídeo é sempre reproduzido
    pausa_entre_passos_ms: int = 1_500
    # avaliação (momento_magico.avaliacao)
    texto_iniciar_avaliacao: str = "Sim"            # botão do aviso de tentativa única
    texto_finalizar_avaliacao: str = "Finalizar Avaliação"
    quantidade_de_perguntas: int = 2
    respostas: tuple[tuple[str, str], ...] = (      # (pergunta, alternativa): só textos validados
        ("Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança.", "SIM"),
        ("Estou ciente de que a Honda poderá entrar em contato comigo, a fim de validar a "
         "visualização desse conteúdo.", "SIM"),
    )
    indicadores_de_conclusao: tuple[str, ...] = (
        "Você já navegou por todo o conteúdo e atingiu o aproveitamento necessário para aprovação",
    )
    indicadores_sequencia_bloqueada: tuple[str, ...] = ("Sequência obrigatória não realizada",)
    indicadores_de_recusa: tuple[str, ...] = ()
    tempo_limite_conclusao_ms: int = 60_000
    texto_ok_aprovacao: str = "OK"
    # confirmação do envio (momento_magico.avaliacao.janela_finalizar): clica no "Sim" dela
    titulo_janela_finalizar: str = "Avaliação - Finalizar"
    mensagem_janela_finalizar: str = "Tem certeza que deseja finalizar a avaliação?"
    texto_confirmar_finalizar: str = "Sim"
    tempo_espera_janela_finalizar_ms: int = 10_000
    # tela de resultado depois do envio (momento_magico.avaliacao.tela_de_resultado): lida e fechada pelo X
    rotulo_data_finalizacao: str = "Finalizada em"
    rotulo_nota: str = "Nota"
    seletor_fechar_resultado: str = ("button:has(i.fa-times), button:has(i.fa-close), "
                                     "a:has(i.fa-times), a:has(i.fa-close)")
    tempo_espera_tela_de_resultado_ms: int = 30_000
    tempo_espera_fechar_resultado_ms: int = 15_000
    # janela opcional pós-conclusão (momento_magico.avaliacao.janela_avaliacao_do_curso): só é fechada
    titulo_janela_avaliacao_do_curso: str = "Deseja Avaliar ou Comentar sobre o curso?"
    seletor_fechar_janela_avaliacao_do_curso: str = (
        'button[aria-label="Fechar a modal"][ng-click="closeModalAvaliarCurso()"]')
    tempo_espera_janela_avaliacao_do_curso_ms: int = 5_000

    @property
    def gabarito(self) -> Gabarito:
        """O Gabarito do domínio montado a partir das respostas configuradas.

        Retorna:
            As respostas validadas e a quantidade de perguntas da avaliação.
        """
        return Gabarito(tuple(RespostaValidada(p, a) for p, a in self.respostas),
                        self.quantidade_de_perguntas)

    # @classmethod recebe a própria classe (cls) em vez de uma instância. É usado como "construtor
    # alternativo", como um método static de fábrica no Java (ConfiguracoesMomentoMagico.of(...)).
    @classmethod
    def da_arvore(cls, arvore: dict[str, Any]) -> ConfiguracoesMomentoMagico:
        """Cria as configurações a partir da árvore lida dos YAML.

        Parâmetros:
            arvore: configuração final (YAML + variáveis de ambiente).

        Retorna:
            As configurações do Momento Mágico.

        Exceções:
            ConfigError: se alguma chave estiver ausente ou inválida.
        """
        def texto(nome: str) -> str:
            """Atalho para momento_magico.textos.<nome>."""
            return str(_obter(arvore, f"momento_magico.textos.{nome}"))

        janela = "momento_magico.avaliacao.janela_avaliacao_do_curso"
        finalizar = "momento_magico.avaliacao.janela_finalizar"
        resultado = "momento_magico.avaliacao.tela_de_resultado"
        return cls(
            texto_secao_cursos_em_andamento=texto("secao_cursos_em_andamento"),
            texto_continuar_estudando=texto("continuar_estudando"),
            texto_nao_matriculado=texto("nao_matriculado"),
            texto_link_catalogo=texto("link_catalogo"),
            texto_curso=texto("curso"),
            texto_detalhes=texto("detalhes"),
            texto_matricular=texto("matricular"),
            texto_sem_qr_code=texto("sem_qr_code"),
            texto_salvar=texto("salvar"),
            texto_acessar_curso=texto("acessar_curso"),
            texto_topico_video=texto("topico_video"),
            texto_avaliacao=texto("avaliacao"),
            texto_aviso_tentativa_unica=texto("aviso_tentativa_unica"),
            texto_meu_historico=texto("meu_historico"),
            seletor_campo_chassi=str(_obter(arvore, "momento_magico.seletores.campo_chassi")),
            seletor_fechar_video=str(_obter(arvore, "momento_magico.seletores.fechar_video")),
            velocidade_video=float(_obter(arvore, "momento_magico.video.velocidade")),
            velocidade_video_segunda_tentativa=float(_obter(arvore,
                                                            "momento_magico.video.velocidade_segunda_tentativa")),
            texto_proximo=str(_obter(arvore, "momento_magico.video.proximo")),
            titulo_janela_nao_concluido=str(_obter(arvore, "momento_magico.video.janela_nao_concluido.titulo")),
            texto_nao_janela_nao_concluido=str(_obter(arvore, "momento_magico.video.janela_nao_concluido.nao")),
            texto_sim_janela_nao_concluido=str(_obter(arvore, "momento_magico.video.janela_nao_concluido.sim")),
            tempo_limite_video_ms=int(_obter(arvore, "momento_magico.video.tempo_limite_ms")),
            espera_registro_video_ms=int(_obter(arvore, "momento_magico.video.espera_registro_ms")),
            indicadores_video_nao_concluido=_textos(arvore, "momento_magico.video.indicadores_nao_concluido"),
            indicadores_video_concluido=_textos(arvore, "momento_magico.video.indicadores_concluido"),
            pausa_entre_passos_ms=int(_obter(arvore, "momento_magico.pausa_entre_passos_ms")),
            texto_iniciar_avaliacao=str(_obter(arvore, "momento_magico.avaliacao.iniciar")),
            texto_finalizar_avaliacao=str(_obter(arvore, "momento_magico.avaliacao.finalizar")),
            quantidade_de_perguntas=int(_obter(arvore, "momento_magico.avaliacao.quantidade_de_perguntas")),
            respostas=_respostas(_obter(arvore, "momento_magico.avaliacao.respostas")),
            indicadores_de_conclusao=_textos(arvore, "momento_magico.avaliacao.indicadores_de_conclusao"),
            indicadores_sequencia_bloqueada=_textos(arvore,
                                                    "momento_magico.avaliacao.indicadores_sequencia_bloqueada"),
            indicadores_de_recusa=_textos(arvore, "momento_magico.avaliacao.indicadores_de_recusa"),
            tempo_limite_conclusao_ms=int(_obter(arvore, "momento_magico.avaliacao.tempo_limite_conclusao_ms")),
            texto_ok_aprovacao=str(_obter(arvore, "momento_magico.avaliacao.aprovacao_ok")),
            titulo_janela_finalizar=str(_obter(arvore, f"{finalizar}.titulo")),
            mensagem_janela_finalizar=str(_obter(arvore, f"{finalizar}.mensagem")),
            texto_confirmar_finalizar=str(_obter(arvore, f"{finalizar}.confirmar")),
            tempo_espera_janela_finalizar_ms=int(_obter(arvore, f"{finalizar}.tempo_espera_ms")),
            rotulo_data_finalizacao=str(_obter(arvore, f"{resultado}.rotulo_data")),
            rotulo_nota=str(_obter(arvore, f"{resultado}.rotulo_nota")),
            seletor_fechar_resultado=str(_obter(arvore, f"{resultado}.fechar")),
            tempo_espera_tela_de_resultado_ms=int(_obter(arvore, f"{resultado}.tempo_espera_ms")),
            tempo_espera_fechar_resultado_ms=int(_obter(arvore, f"{resultado}.tempo_espera_fechar_ms")),
            titulo_janela_avaliacao_do_curso=str(_obter(arvore, f"{janela}.titulo")),
            seletor_fechar_janela_avaliacao_do_curso=str(_obter(arvore, f"{janela}.seletor_fechar")),
            tempo_espera_janela_avaliacao_do_curso_ms=int(_obter(arvore, f"{janela}.tempo_espera_ms")),
        )


@dataclass(frozen=True)
class Configuracoes:
    """Todas as configurações de uma execução do bot.

    Atributos:
        url_portal: endereço do portal (HONDA_PORTAL_URL).
        usuario, senha: credenciais (HONDA_USERNAME, HONDA_PASSWORD); fora do repr.
        headless: navegador sem janela (navegador.headless).
        tempo_limite_ms: espera máxima por elemento (automacao.tempo_limite_ms).
        atraso_digitacao_ms: atraso entre teclas; 0 preenche de uma vez (automacao.atraso_digitacao_ms).
        atraso_entre_acoes_ms: pausa entre ações, opção slow_mo do Playwright (automacao.atraso_entre_acoes_ms).
        canal_navegador: "chrome" (instalado) ou "chromium" (do Playwright); None = Chromium do
            Playwright (navegador.canal).
        seletor_*: seletores CSS do formulário de login (seletores.*).
        momento_magico: textos e tempos do Momento Mágico.
        ambiente: o perfil carregado (APP_ENV).
    """

    url_portal: str
    usuario: str = field(repr=False)  # dado pessoal (CPF): nunca em logs nem no repr
    senha: str = field(repr=False)    # nunca em logs nem no repr
    headless: bool = False
    tempo_limite_ms: int = 60_000
    atraso_digitacao_ms: int = 0
    atraso_entre_acoes_ms: int = 0
    canal_navegador: str | None = "chrome"
    seletor_usuario: str = "input[name='login']"
    seletor_senha: str = "input[name='senha']"
    seletor_entrar: str = "button[type='submit'][aria-label='Entrar']"
    seletor_cookies: str = "button[aria-label='Entendi']"
    seletor_sucesso: str = ""
    # default_factory: cada instância ganha o próprio objeto padrão (veja requisicao_de_login.py).
    momento_magico: ConfiguracoesMomentoMagico = field(default_factory=ConfiguracoesMomentoMagico)
    ambiente: str = AMBIENTE_PADRAO

    @classmethod
    def carregar(cls) -> Configuracoes:
        """Lê o .env (ou o arquivo indicado por ENV_FILE) e depois os YAML do APP_ENV.

        Retorna:
            As configurações completas e validadas.

        Exceções:
            ConfigError: se faltar alguma variável obrigatória, a URL for inválida, o APP_ENV
                não existir ou algum YAML estiver incompleto.
        """
        # load_dotenv copia o .env para os.environ sem sobrescrever variáveis já definidas: por
        # isso uma variável real vence o arquivo.
        load_dotenv(os.getenv("ENV_FILE") or None)
        ambiente = (os.getenv("APP_ENV") or AMBIENTE_PADRAO).strip().lower()

        faltando = [nome for nome in VARIAVEIS_OBRIGATORIAS if not (os.getenv(nome) or "").strip()]
        if faltando:
            raise ConfigError(
                f"Variáveis de ambiente obrigatórias ausentes: {', '.join(faltando)} "
                f"(APP_ENV={ambiente}; defina-as no .env em dev ou no ambiente de execução em prod)")
        url_portal = os.environ["HONDA_PORTAL_URL"].strip()
        if not url_portal.startswith(("https://", "http://")):
            raise ConfigError(f"HONDA_PORTAL_URL deve começar com http:// ou https:// (recebido {url_portal!r})")

        arvore = carregar_arvore(ambiente)
        return cls(
            ambiente=ambiente,
            url_portal=url_portal,
            usuario=os.environ["HONDA_USERNAME"],
            senha=os.environ["HONDA_PASSWORD"],
            headless=bool(_obter(arvore, "navegador.headless")),
            canal_navegador=str(_obter(arvore, "navegador.canal") or "").strip() or None,
            tempo_limite_ms=int(_obter(arvore, "automacao.tempo_limite_ms")),
            atraso_entre_acoes_ms=int(_obter(arvore, "automacao.atraso_entre_acoes_ms")),
            atraso_digitacao_ms=int(_obter(arvore, "automacao.atraso_digitacao_ms")),
            seletor_usuario=str(_obter(arvore, "seletores.usuario")),
            seletor_senha=str(_obter(arvore, "seletores.senha")),
            seletor_entrar=str(_obter(arvore, "seletores.entrar")),
            seletor_cookies=str(_obter(arvore, "seletores.cookies") or ""),
            seletor_sucesso=str(_obter(arvore, "seletores.sucesso") or ""),
            momento_magico=ConfiguracoesMomentoMagico.da_arvore(arvore),
        )
