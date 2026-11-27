"""
DespesaClara - Analisador de execução de despesa por órgão (Sprint 4)

Fluxo do programa (ver Documentos/Arquitetura.md):

    ENTRADA -> VALIDAÇÃO -> LEITURA -> FILTRO -> PROCESSAMENTO -> SAÍDA

Padrões de projeto aplicados na Sprint 4 (ver Documentos/Padrões_de_projeto/Padroes_de_Projeto.md):
    - Chain of Responsibility: regras de validação do arquivo (RegraValidacao)
    - Strategy: formas de entregar o resultado (Exportador)
    - Facade: AnalisadorDespesas esconde o pipeline atrás de um único método
    
Uso:
    python despesaclara.py caminho/do/arquivo.csv
    python despesaclara.py            (o programa pergunta o caminho)
"""
from abc import ABC, abstractmethod
import csv
import os
import re
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation

# --------------------------------------------------------------------------
# Constantes
# --------------------------------------------------------------------------
DELIMITADOR = ";"
COLUNAS_OBRIGATORIAS = [
    "Órgão Superior",
    "Valor Empenhado",
    "Valor Liquidado",
    "Valor Pago",
]
COLUNA_ORGAO = "Órgão Superior"
COLUNA_CODIGO = "Código Órgão Superior"
COLUNAS_ESTAGIOS = {
    "empenhado": "Valor Empenhado",
    "liquidado": "Valor Liquidado",
    "pago": "Valor Pago",
}
CABECALHO_RELATORIO = ["Órgão", "Total Empenhado", "Total Liquidado", "Total Pago"]
LARGURA_ORGAO = 50
ZERO = Decimal("0.00")


# --------------------------------------------------------------------------
# Erros do sistema
# --------------------------------------------------------------------------
class ArquivoInvalido(Exception):
    """O arquivo de entrada não pode ser usado na análise."""


class OperacaoCancelada(Exception):
    """O usuário escolheu não continuar."""


# --------------------------------------------------------------------------
# Componente 1 - Entrada (HU1 CA1 e HU2 CA1)
# --------------------------------------------------------------------------
def pegar_caminho(argumentos):
    """Devolve o caminho do CSV, vindo da linha de comando ou do terminal."""
    if argumentos:
        return argumentos[0]
    return input("Informe o caminho do arquivo CSV: ").strip()


def pedir_orgaos():
    """Pergunta quais órgãos analisar. Nomes ou códigos separados por ';'."""
    texto = input("Órgãos (nomes ou códigos separados por ';', vazio = todos): ")
    return [parte.strip() for parte in texto.split(";") if parte.strip()]


# --------------------------------------------------------------------------
# Componente 2 - Validação (HU1 CA2 a CA5)
# --------------------------------------------------------------------------
def _abrir_csv(caminho):
    """Abre o CSV tentando UTF-8 e, se não der, Latin-1 (padrão do Portal)."""
    for codificacao in ("utf-8-sig", "latin-1"):
        try:
            arquivo = open(caminho, newline="", encoding=codificacao)
            arquivo.read()  # força a decodificação para detectar erro agora
            arquivo.seek(0)
            return arquivo
        except UnicodeDecodeError:
            arquivo.close()
    raise ArquivoInvalido("Não foi possível ler a codificação do arquivo.")


class RegraValidacao(ABC):
    """Elo da cadeia de validação (padrão Chain of Responsibility).

    Cada regra confere uma coisa. Se estiver ok, passa o arquivo para a
    próxima regra; se não, levanta ArquivoInvalido e a cadeia para ali."""

    def __init__(self):
        self._proxima = None

    def encadear(self, proxima):
        """Define a próxima regra e a devolve, para encadear em sequência."""
        self._proxima = proxima
        return proxima

    def validar(self, caminho):
        self._verificar(caminho)
        if self._proxima is not None:
            self._proxima.validar(caminho)

    @abstractmethod
    def _verificar(self, caminho):
        """Levanta ArquivoInvalido se o arquivo não passar nesta regra."""


class RegraExtensaoCsv(RegraValidacao):
    def _verificar(self, caminho):
        if not str(caminho).lower().endswith(".csv"):
            raise ArquivoInvalido(f"O arquivo precisa ter extensão .csv: {caminho}")


class RegraArquivoExiste(RegraValidacao):
    def _verificar(self, caminho):
        if not os.path.isfile(caminho):
            raise ArquivoInvalido(f"Arquivo não encontrado: {caminho}")


class RegraColunasObrigatorias(RegraValidacao):
    def _verificar(self, caminho):
        with _abrir_csv(caminho) as arquivo:
            cabecalho = next(csv.reader(arquivo, delimiter=DELIMITADOR), [])
        faltando = [c for c in COLUNAS_OBRIGATORIAS if c not in cabecalho]
        if faltando:
            raise ArquivoInvalido(
                "CSV incompatível. Colunas faltando: " + ", ".join(faltando)
            )


def montar_cadeia_validacao():
    """Monta a cadeia na ordem: extensão -> existência -> colunas."""
    primeira = RegraExtensaoCsv()
    primeira.encadear(RegraArquivoExiste()).encadear(RegraColunasObrigatorias())
    return primeira


def validar_arquivo(caminho):
    """Roda a cadeia de regras. Devolve True se o arquivo passar em todas."""
    montar_cadeia_validacao().validar(caminho)
    print("Arquivo válido: validação concluída com sucesso.")
    return True


# --------------------------------------------------------------------------
# Componente 3 - Leitura
# --------------------------------------------------------------------------
def ler_dados(caminho):
    """Lê o CSV e devolve uma lista de linhas (cada linha é um dicionário)."""
    with _abrir_csv(caminho) as arquivo:
        return list(csv.DictReader(arquivo, delimiter=DELIMITADOR))


# --------------------------------------------------------------------------
# Componente 4 - Filtro (HU2 CA2 a CA5)
# --------------------------------------------------------------------------
def filtrar_orgaos(dados, orgaos):
    """Mantém só as linhas dos órgãos pedidos (por nome ou código)."""
    if not orgaos:
        resposta = input("Nenhum órgão informado. Processar todos? (s/n): ")
        if resposta.strip().lower() in ("s", "sim"):
            return list(dados)
        raise OperacaoCancelada("Operação cancelada pelo usuário.")

    resultado = []
    for pedido in orgaos:
        busca = pedido.strip().lower()
        encontradas = [
            linha
            for linha in dados
            if linha.get(COLUNA_ORGAO, "").strip().lower() == busca
            or linha.get(COLUNA_CODIGO, "").strip().lower() == busca
        ]
        if not encontradas:
            print(f"Aviso: órgão não encontrado no arquivo: {pedido}")
        for linha in encontradas:
            if linha not in resultado:
                resultado.append(linha)
    return resultado


# --------------------------------------------------------------------------
# Componente 5 - Processamento (HU3)
# --------------------------------------------------------------------------
def converter_valor(texto):
    """Converte '1.234,56' (padrão brasileiro) para Decimal. Vazio vira 0.00.
    Aceita negativos do Portal, que vêm com espaço: '- 1.234,56'."""
    texto = re.sub(r"\s+", "", (texto or "").replace("R$", ""))
    if texto == "":
        return ZERO
    try:
        valor = Decimal(texto.replace(".", "").replace(",", "."))
    except InvalidOperation:
        raise ArquivoInvalido(f"Valor monetário inválido: '{texto}'")
    return valor.quantize(Decimal("0.01"))


def somar_por_orgao(dados):
    """Soma empenho, liquidação e pagamento por órgão, cada um separado."""
    resumo = {}
    for linha in dados:
        orgao = linha[COLUNA_ORGAO].strip()
        total = resumo.setdefault(orgao, {estagio: ZERO for estagio in COLUNAS_ESTAGIOS})
        for estagio, coluna in COLUNAS_ESTAGIOS.items():
            total[estagio] += converter_valor(linha[coluna])
    return resumo


# --------------------------------------------------------------------------
# Componente 6 - Saída (HU4 e HU5)
# --------------------------------------------------------------------------
def _formatar_decimal(valor):
    """1500250.00 -> '1500250,00' (para o CSV)."""
    return f"{valor:.2f}".replace(".", ",")


def formatar_moeda(valor):
    """1500250.00 -> 'R$ 1.500.250,00'."""
    texto = f"{valor:,.2f}"  # 1,500,250.00
    texto = texto.replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + texto


def abreviar_nome(nome, limite=LARGURA_ORGAO):
    """Corta nomes muito longos para a tabela não quebrar."""
    if len(nome) <= limite:
        return nome
    return nome[: limite - 3] + "..."


class Exportador(ABC):
    """Estratégia de saída (padrão Strategy): recebe o resumo e o entrega
    de um jeito específico. Novos formatos = novas subclasses."""

    @abstractmethod
    def exportar(self, resumo):
        """Entrega o resumo ao usuário."""


class ExportadorCsv(Exportador):
    """Grava relatorio_<data>.csv na pasta e devolve o caminho. Se não der
    para gravar, avisa o usuário e devolve None."""

    def __init__(self, pasta="."):
        self.pasta = pasta

    def exportar(self, resumo):
        nome = "relatorio_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".csv"
        caminho = os.path.join(os.path.abspath(self.pasta), nome)
        try:
            with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
                escritor = csv.writer(arquivo, delimiter=DELIMITADOR)
                escritor.writerow(CABECALHO_RELATORIO)
                for orgao, total in resumo.items():
                    escritor.writerow(
                        [orgao] + [_formatar_decimal(total[e]) for e in COLUNAS_ESTAGIOS]
                    )
        except PermissionError:
            print(
                f"Erro: sem permissão para gravar {caminho}. "
                "Se o arquivo estiver aberto em outro programa, feche-o e tente de novo."
            )
            return None
        print(f"Relatório salvo em: {caminho}")
        return caminho


class ExportadorTerminal(Exportador):
    """Mostra a tabela comparativa no terminal, com uma linha de total."""

    LARGURA_VALOR = 20

    def exportar(self, resumo):
        largura = self.LARGURA_VALOR
        cabecalho = (
            f"{'Órgão':<{LARGURA_ORGAO}} {'Empenhado':>{largura}} "
            f"{'Liquidado':>{largura}} {'Pago':>{largura}}"
        )
        print(cabecalho)
        print("-" * len(cabecalho))

        total = {estagio: ZERO for estagio in COLUNAS_ESTAGIOS}
        for orgao, valores in resumo.items():
            print(self._linha(abreviar_nome(orgao), valores))
            for estagio in total:
                total[estagio] += valores[estagio]

        print("-" * len(cabecalho))
        print(self._linha("TOTAL", total))

    def _linha(self, rotulo, valores):
        colunas = " ".join(
            f"{formatar_moeda(valores[e]):>{self.LARGURA_VALOR}}" for e in COLUNAS_ESTAGIOS
        )
        return f"{rotulo:<{LARGURA_ORGAO}} {colunas}"


def salvar_relatorio(resumo, pasta="."):
    """Atalho para ExportadorCsv (mantém a interface usada pelos testes)."""
    return ExportadorCsv(pasta).exportar(resumo)


def imprimir_resumo(resumo):
    """Atalho para ExportadorTerminal (mantém a interface usada pelos testes)."""
    ExportadorTerminal().exportar(resumo)









# --------------------------------------------------------------------------
# Fachada do pipeline (padrão Facade)
# --------------------------------------------------------------------------
class AnalisadorDespesas:
    """Ponto único de entrada do sistema: esconde a ordem das etapas
    (entrada, validação, leitura, filtro, processamento e saída).

    Os exportadores podem ser trocados na criação (injeção da Strategy)."""

    def __init__(self, exportadores=None):
        if exportadores is None:
            exportadores = [ExportadorCsv(), ExportadorTerminal()]
        self.exportadores = exportadores

    def analisar(self, argumentos):
        """Roda o fluxo completo. Devolve 0 se deu certo e 1 se houve erro."""
        try:
            caminho = pegar_caminho(argumentos)
            validar_arquivo(caminho)
            dados = ler_dados(caminho)
            orgaos = pedir_orgaos()
            dados = filtrar_orgaos(dados, orgaos)
            if not dados:
                print("Nenhuma linha encontrada para os órgãos informados.")
                return 1
            resumo = somar_por_orgao(dados)
        except (ArquivoInvalido, OperacaoCancelada) as erro:
            print(f"Erro: {erro}")
            return 1

        for exportador in self.exportadores:
            exportador.exportar(resumo)
        return 0


# --------------------------------------------------------------------------
# Programa principal
# --------------------------------------------------------------------------
def main(argumentos=None):
    if argumentos is None:
        argumentos = sys.argv[1:]
    return AnalisadorDespesas().analisar(argumentos)


if __name__ == "__main__":
    sys.exit(main())