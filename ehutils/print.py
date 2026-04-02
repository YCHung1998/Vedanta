import pandas as pd
from typing import Optional

from rich.console import Console
from rich.text import Text
from rich.table import Table


def df_to_table(
    pandas_dataframe: pd.DataFrame,
    rich_table: Table,
    show_index: bool = True,
    index_name: Optional[str] = None,
) -> Table:
    """
    Convert a pandas.DataFrame obj into a rich.Table obj.

    Args:
        pandas_dataframe (DataFrame): A Pandas DataFrame to be
            converted to a rich Table.
        rich_table (Table): A rich Table that should be populated
            by the DataFrame values.
        show_index (bool): Add a column with a row count to the table.
            Defaults to True.
        index_name (str, optional): The column name to give to the index
            column. Defaults to None, showing no value.
    Returns:
        Table: The rich Table instance passed, populated with the
            DataFrame values.
    """

    if show_index:
        index_name = str(index_name) if index_name else ""
        rich_table.add_column(index_name)

    for column in pandas_dataframe.columns:
        rich_table.add_column(str(column))

    for index, value_list in enumerate(pandas_dataframe.values.tolist()):
        row = [str(index)] if show_index else []
        row += [str(x) for x in value_list]
        rich_table.add_row(*row)

    return rich_table


def pprint(source):
    console = Console()
    if isinstance(source, pd.DataFrame):
        table = Table(show_header=True, header_style="bold magenta")
        table = df_to_table(source, table)
        console.print(table)
    elif isinstance(source, str):
        console.print(Text.from_markup(source))
    else:
        print(source)
        assert True, (
            "Source Not yet supported. "
            "Please use a DataFrame or a string."
        )


if __name__ == "__main__":
    pprint("123")
    df = pd.DataFrame({
        "A": [1, 2, 3],
        "B": [4, 5, 6],
        "C": [7, 8, 9]
    })
    pprint(df)
