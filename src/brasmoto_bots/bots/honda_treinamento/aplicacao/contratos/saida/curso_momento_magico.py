"""Porta de saída CursoMomentoMagico: as páginas do curso Momento Mágico no portal.

Por que existe: separa O QUE o caso de uso precisa (matricular, assistir, responder, enviar,
verificar) de COMO isso é feito nas páginas (infraestrutura/portal/paginas_momento_magico.py).
Contratos com Protocol são explicados em portal_de_treinamento.py.

Todos os métodos rodam na sessão já autenticada por PortalDeTreinamento.realizar_login.
"""
from __future__ import annotations

from typing import Protocol

from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.chassi import Chassi
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.gabarito import Gabarito
from brasmoto_bots.bots.honda_treinamento.dominio.objetos_de_valor.resultado_da_etapa import ResultadoDaEtapa


class CursoMomentoMagico(Protocol):
    """Contrato das páginas do Momento Mágico.

    Comportamento esperado das implementações:
        - Relatar recusas do portal e falhas técnicas como ResultadoDaEtapa, sem lançar exceção.
        - Nunca contornar CAPTCHA/MFA.
        - Nunca informar a conclusão do treinamento sem que o portal a mostre.
    """

    def voltar_ao_inicio(self) -> None:
        """Volta à página onde o fluxo começa, antes do próximo chassi do lote.

        Exceções:
            Pode lançar a exceção da navegação; o caso de uso a transforma em ERRO daquele chassi.
        """
        ...

    def matricular(self, chassi: Chassi) -> ResultadoDaEtapa:
        """Garante que o curso esteja aberto para este chassi, sem repetir uma matrícula existente.

        A implementação lê a situação mostrada pelo portal (nunca um progresso guardado pelo bot):
        se o curso já está em andamento, retoma-o ("Continuar estudando") sem matricular; se não
        há matrícula, segue catálogo -> Momento Mágico -> ficha sem QR Code -> chassi -> salvar.
        Curso em andamento não é curso concluído.

        Parâmetros:
            chassi: chassi entregue pelo vendedor (digitado somente na matrícula nova).

        Retorna:
            SUCESSO com a matrícula salva ou o curso em andamento retomado; JA_CONCLUIDO somente
            se o portal mostrar que o treinamento foi concluído (chassi já cadastrado no curso com
            indicador de conclusão, ou curso retomado que já mostra a conclusão); FALHA para já
            cadastrado sem essa confirmação, qualquer outra recusa ou página inicial sem nenhuma
            das duas situações; BLOQUEADO diante de verificação de segurança.
        """
        ...

    def assistir_video(self) -> ResultadoDaEtapa:
        """Garante o vídeo obrigatório assistido do início ao fim, no próprio player, na velocidade configurada (1.5x).

        O estado do player (por exemplo, "terminado") não prova nada: só o portal registra a
        atividade. Enquanto o portal não mostrar a atividade concluída, a implementação reproduz o
        vídeo desde 00:00 pelo mecanismo normal do player, confere que ele foi reproduzido inteiro,
        dá tempo ao portal para registrar e confere que o portal não recusou. Se o portal recusar
        (janela "Você não assistiu o video até o final"), a implementação responde "Não" e
        reproduz tudo de novo desde 00:00 na velocidade da segunda tentativa (2x); não há
        terceira. Nunca simula reprodução nem pula trechos, e nunca responde "Sim" para sair.

        Retorna:
            SUCESSO depois da reprodução integral sem recusa do portal (ou com a atividade já
            concluída no portal); FALHA se o player não voltar ao início, se a reprodução não
            cobrir o vídeo inteiro ou se o portal recusar as duas reproduções; ERRO se não
            tocar ou não terminar no prazo.
        """
        ...

    def abrir_avaliacao(self) -> ResultadoDaEtapa:
        """Abre a avaliação e identifica o estado dela, sem responder nem iniciar a tentativa.

        É aqui que o portal confirma que a sequência obrigatória (o vídeo) foi registrada: se ele
        mostrar a avaliação bloqueada, a implementação não avança e não inicia a tentativa.

        Retorna:
            SUCESSO com o aviso de tentativa única na tela ou com a avaliação já aberta numa
            pergunta do gabarito; JA_CONCLUIDO se o portal já mostrar a aprovação; FALHA se a
            sequência obrigatória continuar bloqueada; BLOQUEADO se o estado não puder ser
            identificado com segurança.
        """
        ...

    def responder_avaliacao(self, gabarito: Gabarito) -> ResultadoDaEtapa:
        """Inicia a tentativa (só a partir do aviso) e marca as alternativas do gabarito ainda pendentes.

        Parâmetros:
            gabarito: as respostas validadas.

        Retorna:
            SUCESSO somente com todas as perguntas do gabarito marcadas e com a seleção de cada
            alternativa conferida na tela; BLOQUEADO (nada mais é marcado nem enviado) se uma
            pergunta na tela não estiver no gabarito, pois precisa de uma pessoa; FALHA se uma
            alternativa não ficar selecionada ou se faltar alguma pergunta.
        """
        ...

    def enviar_avaliacao(self) -> ResultadoDaEtapa:
        """Clica no botão de envio da avaliação.

        A implementação não pode enviar se responder_avaliacao não tiver conferido todas as
        respostas desta avaliação. O clique não confirma nada: a conclusão é decidida por
        verificar_conclusao.

        Retorna:
            SUCESSO se o portal não recusou o envio; FALHA se recusou ou se as respostas não
            estavam conferidas (nesse caso nada é clicado).
        """
        ...

    def verificar_conclusao(self) -> ResultadoDaEtapa:
        """Verifica se o portal registrou a conclusão do treinamento.

        Retorna:
            SUCESSO somente quando um indicador de conclusão aparece na tela; FALHA quando o
            portal recusa o envio ou não mostra nada no prazo configurado. Janelas que o portal
            abre depois da conclusão (como a de avaliar o curso) são fechadas sem interagir com
            elas e nunca contam como conclusão.
        """
        ...
