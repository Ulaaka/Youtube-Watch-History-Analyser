import dash_bootstrap_components as dbc

from dash import Input, Output, State, callback, dcc, html

from utils.helpers import create_id_name
from queries.container import get_query
from queries.cache import user_cache

from visual.advanced_graphs import create_bump_graph
from visual.basic_graphs import (
    create_horizontal_bar_graph,
    create_pie_graph,
    create_stacked_bar_graph
)
from visual.components import (
    create_accordion,
    create_block,
    create_card,
    create_table,
    create_wrapping_card
)
from visual.inputs import (
    create_button,
    create_dropdown,
    create_filter_panel
)
from visual.theme import style_graph


PAGE_NAME = "years_trend"
name_dict = create_id_name(page_name=PAGE_NAME)

ACCORDION_ID = name_dict["accordion"]
DOWNLOAD_ID = name_dict["download"]
DOWNLOAD_BUTTON_ID = name_dict["download_button"]

SHOW_BY_ID = f"{PAGE_NAME}_show_by"
MAIN_GRAPH_ID = f"{PAGE_NAME}_graph_main"
BUMP_GRAPH_ID = f"{PAGE_NAME}_graph_bump"
COMPOSITION_GRAPH_ID = f"{PAGE_NAME}_graph_composition"
RANKING_GRAPH_ID = f"{PAGE_NAME}_graph_ranking"

BUMP_TITLE_ID = f"{PAGE_NAME}_bump_title"
COMPOSITION_TITLE_ID = f"{PAGE_NAME}_composition_title"

ROW_ID = f"{PAGE_NAME}_row"


def years_trend_layout():
    card_page = create_card("Watch Activity For All Years")

    show_by_dropdown = create_dropdown(
        id=SHOW_BY_ID,
        text="Show By",
        options=["Category", "Video Type"],
        value="Category",
        size=4,
        as_row=True
    )

    download_button = create_button(id=DOWNLOAD_BUTTON_ID)
    accordion = create_accordion(id=ACCORDION_ID)
    filter_panel = create_filter_panel(row_list=[show_by_dropdown])

    graphs = \
        [
            create_wrapping_card("Busiest years", MAIN_GRAPH_ID, 12),
            create_wrapping_card("Rank changes by year", BUMP_GRAPH_ID, 12, title_id=BUMP_TITLE_ID),
            create_wrapping_card("By category", COMPOSITION_GRAPH_ID, 7, title_id=COMPOSITION_TITLE_ID),
            create_wrapping_card("Ranked by year", RANKING_GRAPH_ID, 5),
        ]

    return html.Div([
        card_page,
        html.Br(),
        filter_panel,
        html.Br(),
        dbc.Row(id=ROW_ID, className="mb-3 g-3"),
        dbc.Row(graphs, className="g-3 mb-4"),
        html.Br(),
        download_button,
        accordion,
        dcc.Download(id=DOWNLOAD_ID)
    ])


@user_cache
def years_trend_result(chosen):
    return get_query().trends.yearly_trend_update(
        category_or_type=chosen
    )


@user_cache
def build_years_trend(chosen):
    main_df, composition_df, ranking_df, df_total, df_avg, highlight = years_trend_result(chosen)
    main_df = main_df.copy()

    figure_main = style_graph(create_stacked_bar_graph(
        main_df,
        chosen,
        x_axis="Year",
        y_axis="Sub Count",
        hover=["Total Count", "Year Start", "Year End"]
        ), height=380
    )

    figure_bump = style_graph(
        create_bump_graph(
            main_df,
            "Year",
            chosen,
            "Rank",
            highlight=highlight
        ), height=max(340, 30 * main_df[chosen].nunique())
    )

    figure_composition = style_graph(
        create_pie_graph(
            composition_df,
            "Total Count",
            chosen
        ), height=340
    )

    figure_ranking = style_graph(
        create_horizontal_bar_graph(
            ranking_df,
            "Total Count",
            "Year"
        ), height=340
    )

    stats = [
        create_block(label="Total Number of Videos", value=df_total, size=6),
        create_block(label="Average Number of Videos Per Year", value=df_avg, size=6)
    ]

    accordion = \
    [
        dbc.AccordionItem(
            create_table(table_df=main_df),
            title="Show Table"
        )
    ]

    return (figure_main, figure_bump, figure_composition, figure_ranking, accordion, stats,
            f"{chosen} rank changes by year", f"By {chosen.lower()}")


@callback(
    Output(MAIN_GRAPH_ID, "figure"),
    Output(BUMP_GRAPH_ID, "figure"),
    Output(COMPOSITION_GRAPH_ID, "figure"),
    Output(RANKING_GRAPH_ID, "figure"),
    Output(ACCORDION_ID, "children"),
    Output(ROW_ID, "children"),
    Output(BUMP_TITLE_ID, "children"),
    Output(COMPOSITION_TITLE_ID, "children"),
    Input(SHOW_BY_ID, "value")
)
def update_graph(chosen):
    return build_years_trend(chosen)


@callback(
    Output(DOWNLOAD_ID, "data"),
    Input(DOWNLOAD_BUTTON_ID, "n_clicks"),
    State(SHOW_BY_ID, "value"),
    prevent_initial_call=True
)
def download_year_trend_csv(_, chosen):
    main_df, *_ = years_trend_result(chosen)

    return dcc.send_data_frame(
        main_df.to_csv,
        "year_trend_all_years.csv",
        index=False
    )
