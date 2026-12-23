from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from brasmoto_bots.bots.momento_magico.aplicacao.casos_de_uso.caso_de_uso_momento_magico import (
    CasoDeUsoMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.aplicacao.contratos.entrada.processar_momento_magico import (
    ProcessarMomentoMagico,
)
from brasmoto_bots.bots.momento_magico.configuracoes import Configuracoes
from brasmoto_bots.bots.momento_magico.infraestrutura.navegador.sessao_do_navegador import SessaoDoNavegador
from brasmoto_bots.bots.momento_magico.infraestrutura.portal.paginas_momento_magico import PaginasMomentoMagico
from brasmoto_bots.bots.momento_magico.infraestrutura.portal.portal_academia import PortalAcademia


@contextmanager
def montar_caso_de_uso_momento_magico(configuracoes: Configuracoes) -> Iterator[ProcessarMomentoMagico]:
    with SessaoDoNavegador(configuracoes) as pagina:
        yield CasoDeUsoMomentoMagico(PortalAcademia(pagina, configuracoes),
                                     PaginasMomentoMagico(pagina, configuracoes))
