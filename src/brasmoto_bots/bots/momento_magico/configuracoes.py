from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from brasmoto_bots.bots.momento_magico.dominio.objetos_de_valor.credenciais import Credenciais
from brasmoto_bots.shared.configuration.loader import (
    DEFAULT_ENVIRONMENT,
    PRODUCTION_ENVIRONMENT,
    get_bool,
    get_float,
    get_int,
    get_optional_str,
    get_str,
    get_str_list,
    load_configuration,
)
from brasmoto_bots.shared.exceptions import ConfigError

NOME_DO_BOT = "momento-magico"
VARIAVEIS_OBRIGATORIAS = ("HONDA_PORTAL_URL",)
CANAIS_SUPORTADOS = ("chrome", "chromium")
_VARIAVEL_DE_USUARIO = re.compile(r"HONDA_CONTA_(\w+)_USUARIO")


def _exigir_maior_que_zero(nome: str, valor: float) -> None:
    if valor <= 0:
        raise ConfigError(f"{nome} deve ser maior que zero (recebido {valor})")


def _exigir_nao_negativo(nome: str, valor: float) -> None:
    if valor < 0:
        raise ConfigError(f"{nome} não pode ser negativo (recebido {valor})")


def _validar_url_do_portal(url: str, ambiente: str) -> None:
    try:
        partes = urlsplit(url)
        host = partes.hostname
        credenciais_na_url = partes.username is not None or partes.password is not None
    except ValueError:
        raise ConfigError("HONDA_PORTAL_URL não é uma URL válida") from None
    if partes.scheme not in ("http", "https") or not host:
        raise ConfigError("HONDA_PORTAL_URL deve ser uma URL http:// ou https:// com endereço")
    if credenciais_na_url:
        raise ConfigError("HONDA_PORTAL_URL não pode conter usuário ou senha")
    if ambiente == PRODUCTION_ENVIRONMENT and partes.scheme != "https":
        raise ConfigError(f"HONDA_PORTAL_URL deve usar https:// em {PRODUCTION_ENVIRONMENT}")


def _contas_das_lojas(variaveis: Mapping[str, str]) -> dict[str, Credenciais]:
    contas: dict[str, Credenciais] = {}
    for nome, usuario in variaveis.items():
        if not (encontrada := _VARIAVEL_DE_USUARIO.fullmatch(nome)):
            continue
        loja = encontrada.group(1)
        senha = variaveis.get(f"HONDA_CONTA_{loja}_SENHA") or variaveis.get("HONDA_SENHA", "")
        if usuario.strip() and senha:
            contas[loja] = Credenciais(usuario.strip(), senha)
    return contas


@dataclass(frozen=True)
class ConfiguracoesMomentoMagico:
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
    texto_sim_janela_nao_concluido: str = "Sim"
    tempo_limite_video_ms: int = 600_000
    espera_registro_video_ms: int = 5_000
    indicadores_video_nao_concluido: tuple[str, ...] = ("Você não assistiu o vídeo até o final",)
    indicadores_video_concluido: tuple[str, ...] = ()
    pausa_entre_passos_ms: int = 1_500
    texto_iniciar_avaliacao: str = "Sim"
    texto_finalizar_avaliacao: str = "Finalizar Avaliação"
    quantidade_de_perguntas: int = 2
    perguntas_da_avaliacao: tuple[str, ...] = (
        "Confirmo que visualizei todo o conteúdo sobre pilotagem com segurança.",
        "Estou ciente de que a Honda poderá entrar em contato comigo, a fim de validar a "
        "visualização desse conteúdo.",
    )
    prazo_resposta_vendedor_ms: int = 1_800_000
    indicadores_de_conclusao: tuple[str, ...] = (
        "Você já navegou por todo o conteúdo e atingiu o aproveitamento necessário para aprovação",
    )
    indicadores_sequencia_bloqueada: tuple[str, ...] = ("Sequência obrigatória não realizada",)
    indicadores_de_recusa: tuple[str, ...] = ()
    tempo_limite_conclusao_ms: int = 60_000
    texto_ok_aprovacao: str = "OK"
    titulo_janela_finalizar: str = "Avaliação - Finalizar"
    mensagem_janela_finalizar: str = "Tem certeza que deseja finalizar a avaliação?"
    texto_confirmar_finalizar: str = "Sim"
    tempo_espera_janela_finalizar_ms: int = 10_000
    rotulo_data_finalizacao: str = "Finalizada em"
    rotulo_nota: str = "Nota"
    seletor_fechar_resultado: str = ("button:has(i.fa-times), button:has(i.fa-close), "
                                     "a:has(i.fa-times), a:has(i.fa-close)")
    tempo_espera_tela_de_resultado_ms: int = 30_000
    tempo_espera_fechar_resultado_ms: int = 15_000
    titulo_janela_avaliacao_do_curso: str = "Deseja Avaliar ou Comentar sobre o curso?"
    seletor_fechar_janela_avaliacao_do_curso: str = "#first-modal-avaliar-comentar"
    tempo_espera_janela_avaliacao_do_curso_ms: int = 5_000

    @property
    def respostas_da_avaliacao(self) -> tuple[tuple[str, str], ...]:
        return tuple((pergunta, "SIM") for pergunta in self.perguntas_da_avaliacao)

    def __post_init__(self) -> None:
        for nome in ("velocidade_video", "velocidade_video_segunda_tentativa", "tempo_limite_video_ms",
                     "tempo_limite_conclusao_ms", "prazo_resposta_vendedor_ms", "tempo_espera_janela_finalizar_ms",
                     "tempo_espera_tela_de_resultado_ms", "tempo_espera_fechar_resultado_ms",
                     "tempo_espera_janela_avaliacao_do_curso_ms"):
            _exigir_maior_que_zero(nome, getattr(self, nome))
        for nome in ("espera_registro_video_ms", "pausa_entre_passos_ms", "quantidade_de_perguntas"):
            _exigir_nao_negativo(nome, getattr(self, nome))
        if len(self.perguntas_da_avaliacao) != self.quantidade_de_perguntas:
            raise ConfigError(f"momento_magico.avaliacao.perguntas tem {len(self.perguntas_da_avaliacao)} "
                              f"pergunta(s), mas quantidade_de_perguntas é {self.quantidade_de_perguntas}")

    @classmethod
    def da_arvore(cls, arvore: dict[str, Any]) -> ConfiguracoesMomentoMagico:
        def texto(nome: str) -> str:
            return get_str(arvore, f"momento_magico.textos.{nome}")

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
            seletor_campo_chassi=get_str(arvore, "momento_magico.seletores.campo_chassi"),
            seletor_fechar_video=get_str(arvore, "momento_magico.seletores.fechar_video"),
            velocidade_video=get_float(arvore, "momento_magico.video.velocidade"),
            velocidade_video_segunda_tentativa=get_float(arvore, "momento_magico.video.velocidade_segunda_tentativa"),
            texto_proximo=get_str(arvore, "momento_magico.video.proximo"),
            titulo_janela_nao_concluido=get_str(arvore, "momento_magico.video.janela_nao_concluido.titulo"),
            texto_nao_janela_nao_concluido=get_str(arvore, "momento_magico.video.janela_nao_concluido.nao"),
            texto_sim_janela_nao_concluido=get_str(arvore, "momento_magico.video.janela_nao_concluido.sim"),
            tempo_limite_video_ms=get_int(arvore, "momento_magico.video.tempo_limite_ms"),
            espera_registro_video_ms=get_int(arvore, "momento_magico.video.espera_registro_ms"),
            indicadores_video_nao_concluido=get_str_list(arvore, "momento_magico.video.indicadores_nao_concluido"),
            indicadores_video_concluido=get_str_list(arvore, "momento_magico.video.indicadores_concluido"),
            pausa_entre_passos_ms=get_int(arvore, "momento_magico.pausa_entre_passos_ms"),
            texto_iniciar_avaliacao=get_str(arvore, "momento_magico.avaliacao.iniciar"),
            texto_finalizar_avaliacao=get_str(arvore, "momento_magico.avaliacao.finalizar"),
            quantidade_de_perguntas=get_int(arvore, "momento_magico.avaliacao.quantidade_de_perguntas"),
            perguntas_da_avaliacao=get_str_list(arvore, "momento_magico.avaliacao.perguntas"),
            prazo_resposta_vendedor_ms=get_int(arvore, "momento_magico.avaliacao.prazo_resposta_vendedor_ms"),
            indicadores_de_conclusao=get_str_list(arvore, "momento_magico.avaliacao.indicadores_de_conclusao"),
            indicadores_sequencia_bloqueada=get_str_list(arvore,
                                                         "momento_magico.avaliacao.indicadores_sequencia_bloqueada"),
            indicadores_de_recusa=get_str_list(arvore, "momento_magico.avaliacao.indicadores_de_recusa"),
            tempo_limite_conclusao_ms=get_int(arvore, "momento_magico.avaliacao.tempo_limite_conclusao_ms"),
            texto_ok_aprovacao=get_str(arvore, "momento_magico.avaliacao.aprovacao_ok"),
            titulo_janela_finalizar=get_str(arvore, f"{finalizar}.titulo"),
            mensagem_janela_finalizar=get_str(arvore, f"{finalizar}.mensagem"),
            texto_confirmar_finalizar=get_str(arvore, f"{finalizar}.confirmar"),
            tempo_espera_janela_finalizar_ms=get_int(arvore, f"{finalizar}.tempo_espera_ms"),
            rotulo_data_finalizacao=get_str(arvore, f"{resultado}.rotulo_data"),
            rotulo_nota=get_str(arvore, f"{resultado}.rotulo_nota"),
            seletor_fechar_resultado=get_str(arvore, f"{resultado}.fechar"),
            tempo_espera_tela_de_resultado_ms=get_int(arvore, f"{resultado}.tempo_espera_ms"),
            tempo_espera_fechar_resultado_ms=get_int(arvore, f"{resultado}.tempo_espera_fechar_ms"),
            titulo_janela_avaliacao_do_curso=get_str(arvore, f"{janela}.titulo"),
            seletor_fechar_janela_avaliacao_do_curso=get_str(arvore, f"{janela}.seletor_fechar"),
            tempo_espera_janela_avaliacao_do_curso_ms=get_int(arvore, f"{janela}.tempo_espera_ms"),
        )


@dataclass(frozen=True)
class ConfiguracoesIntegracao:
    url_callback: str = ""
    tentativas_callback: int = 5
    intervalo_callback_s: int = 15
    tempo_limite_callback_s: int = 10

    def __post_init__(self) -> None:
        for nome in ("tentativas_callback", "intervalo_callback_s", "tempo_limite_callback_s"):
            _exigir_maior_que_zero(nome, getattr(self, nome))

    @classmethod
    def da_arvore(cls, arvore: dict[str, Any]) -> ConfiguracoesIntegracao:
        return cls(
            url_callback=get_optional_str(arvore, "integracao.url_callback"),
            tentativas_callback=get_int(arvore, "integracao.tentativas_callback"),
            intervalo_callback_s=get_int(arvore, "integracao.intervalo_callback_s"),
            tempo_limite_callback_s=get_int(arvore, "integracao.tempo_limite_callback_s"),
        )


@dataclass(frozen=True)
class Configuracoes:
    url_portal: str
    contas: Mapping[str, Credenciais] = field(default_factory=dict, repr=False)
    loja_unica: str = ""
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
    momento_magico: ConfiguracoesMomentoMagico = field(default_factory=ConfiguracoesMomentoMagico)
    integracao: ConfiguracoesIntegracao = field(default_factory=ConfiguracoesIntegracao)
    ambiente: str = DEFAULT_ENVIRONMENT

    def __post_init__(self) -> None:
        _exigir_maior_que_zero("tempo_limite_ms", self.tempo_limite_ms)
        _exigir_nao_negativo("atraso_entre_acoes_ms", self.atraso_entre_acoes_ms)
        _exigir_nao_negativo("atraso_digitacao_ms", self.atraso_digitacao_ms)
        if self.canal_navegador is not None and self.canal_navegador not in CANAIS_SUPORTADOS:
            raise ConfigError(f"navegador.canal inválido: {self.canal_navegador!r}. "
                              f"Suportados: {', '.join(CANAIS_SUPORTADOS)}")

    def conta_da_loja(self, loja: str) -> Credenciais | None:
        return self.contas.get((self.loja_unica or loja).strip().upper())

    @classmethod
    def carregar(cls) -> Configuracoes:
        carregada = load_configuration(NOME_DO_BOT)
        ambiente = carregada.environment

        faltando = [nome for nome in VARIAVEIS_OBRIGATORIAS if not (os.getenv(nome) or "").strip()]
        if faltando:
            raise ConfigError(
                f"Variáveis de ambiente obrigatórias ausentes: {', '.join(faltando)} "
                f"(APP_ENV={ambiente}; defina-as no .env em dev ou no ambiente de execução em prod)")
        url_portal = os.environ["HONDA_PORTAL_URL"].strip()
        _validar_url_do_portal(url_portal, ambiente)

        arvore = carregada.bot
        return cls(
            ambiente=ambiente,
            url_portal=url_portal,
            contas=_contas_das_lojas(os.environ),
            loja_unica=(os.getenv("HONDA_LOJA_UNICA") or "").strip(),
            headless=get_bool(arvore, "navegador.headless"),
            canal_navegador=get_optional_str(arvore, "navegador.canal") or None,
            tempo_limite_ms=get_int(arvore, "automacao.tempo_limite_ms"),
            atraso_entre_acoes_ms=get_int(arvore, "automacao.atraso_entre_acoes_ms"),
            atraso_digitacao_ms=get_int(arvore, "automacao.atraso_digitacao_ms"),
            seletor_usuario=get_str(arvore, "seletores.usuario"),
            seletor_senha=get_str(arvore, "seletores.senha"),
            seletor_entrar=get_str(arvore, "seletores.entrar"),
            seletor_cookies=get_optional_str(arvore, "seletores.cookies"),
            seletor_sucesso=get_optional_str(arvore, "seletores.sucesso"),
            momento_magico=ConfiguracoesMomentoMagico.da_arvore(arvore),
            integracao=ConfiguracoesIntegracao.da_arvore(arvore),
        )
