import pandas as pd
import numpy as np
from .base_queries import BaseQueries

class TrendQueries:
    def __init__(self, db, user_id):
        base = BaseQueries(db, user_id)
        self.base = base
        self.user_id = user_id
        self.history_table = base.history_table
        self.con = base.con
        self.USER_FILTER = base.USER_FILTER
        self.quarter_month_map = {
            1: [1, 2, 3],
            2: [4, 5, 6],
            3: [7, 8, 9],
            4: [10, 11, 12]
        }
    def last_days_trend(self, category_or_type, lower_limit, upper_limit):
        """
        Finds the daily trend between two day positions (1 = last day in the history)
        :param category_or_type: "Category" to group by video category, otherwise video type
        :param lower_limit: newest day to include (inclusive)
        :param upper_limit: oldest day to include (inclusive)
        :return: main, composition and ranking dataframes, total count,
                 average daily count (rounded up) and top 5 highlight
        """

        chosen = "video_category" if category_or_type == "Category" else "video_type"

        def empty_result():
            return (
                pd.DataFrame(columns=['Date', 'Day of Week', category_or_type, 'Sub Count', 'Total Count', 'Rank']),
                pd.DataFrame(columns=[category_or_type, 'Total Count']),
                pd.DataFrame(columns=['Date', 'Total Count']),
                0,
                0,
                pd.Series(name=category_or_type, dtype=object)
            )

        last_day = self.base.last_day()
        if last_day is None:
            return empty_result()

        df = self.history_table.copy()
        df['time_stamp'] = df['time_stamp'].dt.normalize()

        last_day = pd.Timestamp(last_day).normalize()
        start_day = last_day - pd.Timedelta(days=upper_limit - 1)
        end_day = last_day - pd.Timedelta(days=lower_limit - 1)

        df = df[df['time_stamp'].between(start_day, end_day)].copy()
        if df.empty:
            return empty_result()

        df["week_day"] = df["time_stamp"].dt.day_name()
        daily = df.groupby(["time_stamp", "week_day", chosen]).size().reset_index(name="type_count")

        daily["total_count"] = daily.groupby("time_stamp")["type_count"].transform("sum")
        daily["time_stamp"] = daily["time_stamp"].dt.strftime("%Y-%m-%d")
        result = daily.rename(columns={"time_stamp": "Date", "week_day": "Day of Week",
                                       chosen: category_or_type, "type_count": "Sub Count",
                                       "total_count": "Total Count"})\
                      .sort_values('Date').reset_index(drop=True)

        result["Rank"] = result.groupby("Date")["Sub Count"].rank(method="first", ascending=False).astype(int)

        latest_date = result["Date"].max()
        highlight = result[result["Date"] == latest_date].sort_values("Rank").head(5)[category_or_type]

        category_or_type_result = result.groupby(category_or_type, as_index=False)["Sub Count"].sum()\
                    .rename(columns={'Sub Count': 'Total Count'})\
                    .sort_values('Total Count', ascending=False)

        ranking_result = result.groupby("Date", as_index=False)["Sub Count"].sum()\
                    .rename(columns={'Sub Count': 'Total Count'})\
                    .sort_values('Total Count', ascending=False)

        totals = ranking_result["Total Count"]

        return result, category_or_type_result, ranking_result, totals.sum(), np.ceil(totals.mean()), highlight

    def daily_trend(self, category_or_type, current_date):
        """
        Finds the trend over the given date, show in hours
        :param category_or_type: Defines whether to show the graph in terms of categories or video types
        :param current_date: Defines the date to filter to
        :return df: Filtered dataframe to the given args
        """

        sql = f"""
            SELECT video_name, video_url, video_type, video_category, time_stamp
            FROM watch_history
            WHERE {self.USER_FILTER}
            AND time_stamp >= CAST(? AS DATE)
            AND time_stamp <  CAST(? AS DATE) + INTERVAL 1 DAY
            ORDER BY time_stamp ASC
        """

        df = self.con.execute(sql, [self.user_id, current_date, current_date]).df()\
            .rename(columns={'video_name': 'Name', 'video_url': 'URL', 'video_category': 'Category',
                            'video_type': 'Type', 'time_stamp': 'Timestamp'})

        pivoted = (
            pd.crosstab(df['Timestamp'].dt.hour, df[category_or_type])
            .reindex(range(24), fill_value=0)
            .rename_axis('Hour')
        )

        return self.base.add_index_col(df=df), pivoted

    def weekly_trend_updated(self, category_or_type, lower_limit, upper_limit):
        """
        Finds the trend over the last given number of weeks
        :param category_or_type: Defines whether to show the graph in terms of categories or video types
        :param limit: Defines number of latest months to show
        :return df: Main, composition and ranking dataframes
        """

        chosen = "video_category" if category_or_type == "Category" else "video_type"

        df = self.history_table.copy()

        df['time_stamp'] = df['time_stamp'].dt.normalize()

        df['first_day'] = df['time_stamp'] - df['time_stamp'].dt.weekday * pd.Timedelta(days=1)
        df['Week'] = df['first_day'].astype(str) + ' - ' +(df['first_day'] + pd.Timedelta(days=6)).astype(str)

        df['ranked'] = df['first_day'].rank(method = 'dense', ascending = False)
        df = df[(df['ranked'] <= upper_limit) & (df['ranked'] >= lower_limit)]

        daily = df.groupby(['Week', chosen], as_index = False).size().rename(columns = {"size" : "type_count"})
        daily["total_count"] = daily.groupby(['Week'])['type_count'].transform('sum')

        # week trend
        main_result = daily.sort_values(["Week", "total_count", "type_count"])\
                    .rename(columns={
                        chosen: category_or_type,
                        "type_count": "Sub Count",
                        "total_count": "Total Count"
                    })\
                    .reset_index(drop=True)

        main_result["Rank"] = main_result.groupby("Week")["Sub Count"].rank(method="first", ascending=False).astype(int)

        latest_week = main_result["Week"].max()
        highlight = main_result[main_result["Week"] == latest_week].sort_values("Rank").head(5)[category_or_type]

        category_or_type_result = df.groupby(chosen, as_index = False).size()\
                    .rename(columns = {chosen : category_or_type, 'size' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        ranking_result  =  df.groupby("Week", as_index = False).size()\
                    .rename(columns = {'size' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        dropped = ranking_result["Total Count"]

        return main_result, category_or_type_result, ranking_result, dropped.sum(), np.ceil(dropped.mean()), highlight

    def monthly_trend_updated(self, category_or_type, lower_limit, upper_limit):
        """
        Finds the trend over the last given number of months
        :param category_or_type: Defines whether to show the graph in terms of categories or video types
        :param limit: Defines number of latest months to show
        :return df: Main, composition and ranking dataframes
        """
        chosen = "video_category" if category_or_type == "Category" else "video_type"

        df = self.history_table.copy()

        df['Month'] = df['time_stamp'].dt.strftime("%Y-%m")

        df['ranked'] =  df['Month'].rank(method = 'dense', ascending = False)

        # rank will not be needed
        df = df[(df['ranked'] <= upper_limit) & (df['ranked'] >= lower_limit)]
        daily = df.groupby(['Month', chosen]).size().reset_index(name="type_count")

        daily["total_count"] = daily.groupby(['Month'])['type_count'].transform('sum')

        result = daily.sort_values(["Month", "total_count", "type_count"])\
                    .rename(columns={
                        chosen: category_or_type,
                        "type_count": "Sub Count",
                        "total_count": "Total Count"
                    })\
                    .reset_index(drop=True)

        result["Rank"] = result.groupby("Month")["Sub Count"].rank(method="first", ascending=False).astype(int)

        latest_week = result["Month"].max()
        highlight = result[result["Month"] == latest_week].sort_values("Rank").head(5)[category_or_type]

        category_or_type_result = result.groupby(category_or_type, as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        ranking_result = result.groupby("Month", as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        dropped = ranking_result["Total Count"]

        return result, category_or_type_result, ranking_result, dropped.sum(), np.ceil(dropped.mean()), highlight

    def available_months(self):
        """
        Ordered months in the history as "YYYY-MM"
        """
        months = self.history_table["time_stamp"].dt.strftime("%Y-%m")
        return sorted(months.unique(), reverse=True)


    def available_weeks(self):
        """
        Ordered monday of each week
        """
        days = self.history_table["time_stamp"].dt.normalize()
        mondays = days - pd.to_timedelta(days.dt.weekday, unit="D")
        return sorted(mondays.dt.strftime("%Y-%m-%d").unique(), reverse=True)

    def available_days(self):
        """
        First and last day of recorded history
        """

        df = self.history_table.copy()
        date_col = df["time_stamp"].dt.normalize()
        return date_col.min().date(), date_col.max().date()


    def quarter_trend_updated(self, category_or_type, year):
        """
        Finds the trend over each quarters of the given year
        :param category_or_type: Defines whether to show the graph in terms of categories or video types
        :return df: Main, composition and ranking dataframes
        """
        chosen = "video_category" if category_or_type == "Category" else "video_type"

        df = self.history_table.copy()

        df = df.assign(Year=df['time_stamp'].dt.year, month=df['time_stamp'].dt.month)

        df['Quarter'] = np.where(df['month'].isin(self.quarter_month_map[1]), 1,
                        np.where(df['month'].isin(self.quarter_month_map[2]), 2,
                        np.where(df['month'].isin(self.quarter_month_map[3]), 3, 4)))


        df['Quarter_Start'] = df.groupby(['Year', 'Quarter'])['time_stamp'].transform('min').dt.strftime("%Y-%m-%d")
        df['Quarter_End'] = df.groupby(['Year', 'Quarter'])['time_stamp'].transform('max').dt.strftime("%Y-%m-%d")

        daily = df.groupby(['Year', 'Quarter', chosen]).agg(
            type_count=('historyID', 'nunique'),
            min_date=('Quarter_Start', 'first'),
            max_date=('Quarter_End', 'first')
        ).reset_index()

        daily["total_count"] = daily.groupby(['Year', 'Quarter'])['type_count'].transform('sum')

        daily = daily[daily['Year'] == year]

        result = daily.sort_values(['Year', 'Quarter', "total_count", "type_count"])\
                    .rename(columns={
                        'min_date': 'Start Date',
                        'max_date': 'End Date',
                        chosen: category_or_type,
                        "type_count": "Sub Count",
                        "total_count": "Total Count"
                    })\
                    .reset_index(drop=True)

        result['Year-Quarter'] = result['Year'].astype('str') + " - " + result['Quarter'].astype('str')
        result = result.drop(columns=['Year', 'Quarter'])

        result["Rank"] = result.groupby("Year-Quarter")["Sub Count"].rank(method="first", ascending=False).astype(int)

        year_df = df[df['Year'] == year]
        latest_quarter = year_df["Quarter"].max()
        last_quarter = f"{year} - {latest_quarter}"

        highlight = (
            result[result["Year-Quarter"] == last_quarter]
            .sort_values("Rank")
            .head(5)[category_or_type]
            if last_quarter is not None
            else result[category_or_type].iloc[0:0]
        )

        category_or_type_result = result.groupby(category_or_type, as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        ranking_result = result.groupby("Year-Quarter", as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        dropped = ranking_result["Total Count"]

        return result, category_or_type_result, ranking_result, dropped.sum(), np.ceil(dropped.mean()), highlight

    def yearly_trend_update(self, category_or_type, limit = 6):
        """
        Finds the trend over the distinct found years in watch history
        :param category_or_type: Defines whether to show the graph in terms of categories or video types
        :param limit: Defines the latest number of years to show
        :return df: Main, composition and ranking dataframes
        """

        chosen = "video_category" if category_or_type == "Category" else "video_type"

        df = self.history_table.copy()

        df['Year'] = df['time_stamp'].dt.year

        df['ranked'] =  df['Year'].rank(method = 'dense', ascending = False)

        df = df[df['ranked'] <= limit]

        df['yearly_start'] = df.groupby('Year')['time_stamp'].transform('min').dt.strftime("%Y-%m-%d")
        df['yearly_end'] = df.groupby('Year')['time_stamp'].transform('max').dt.strftime("%Y-%m-%d")

        daily = df.groupby(['Year', chosen]).agg(
            type_count=('historyID', 'nunique'), 
            min_date=('yearly_start', 'first'), 
            max_date=('yearly_end', 'first')
        ).reset_index()

        daily["total_count"] = daily.groupby('Year')['type_count'].transform('sum')

        result = daily.sort_values(["Year", "total_count", "type_count"])\
                    .rename(columns={
                        chosen: category_or_type,
                        "type_count": "Sub Count",
                        "total_count": "Total Count",
                        "min_date" : 'Year Start',
                        "max_date" : "Year End"
                    })\
                    .reset_index(drop=True)

        result["Rank"] = result.groupby("Year")["Sub Count"].rank(method="first", ascending=False).astype(int)

        last_quarter = df[df["ranked"] == 1]["Year"].iloc[0]
        highlight = result[result["Year"] == last_quarter].sort_values("Rank").head(5)[category_or_type]

        category_or_type_result = result.groupby(category_or_type, as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        ranking_result = result.groupby("Year", as_index = False)["Sub Count"].sum()\
                    .rename(columns = {'Sub Count' : 'Total Count'})\
                    .sort_values('Total Count', ascending = False)

        dropped = ranking_result["Total Count"]

        return result, category_or_type_result, ranking_result, dropped.sum(), np.ceil(dropped.mean()), highlight

    def interest_trend(self, limit, year=None, video_type=None):
        """
        Finds category trend over the selected year (split into months) or the whole time (years)

        THRESHOLD defines in the top given categories, how many times does the category have to appear to show it as highlighted.
        Basically, what number should justify that channel to be highlighted.

        :param limit: Defines the number of top channels to show (Top 10, 20 etc)
        :param year: If given, the result is in months, else, in distinct number of years found.
        :param video_type: if given, filters the dataframe to video type (reel, video, unavailable)
        :param video_category: if given, filters the dataframe to video category (Music, Blogs etc)
        :return df, channels_top :  Filtered dataframe and a list of channels to be highlighted
        """

        THRESHOLD = 100

        df = self.history_table.copy()
        df = df.assign(Year=df['time_stamp'].dt.year, Month=pd.Categorical(df['time_stamp'].dt.month_name(), categories=self.base.month_order, ordered=True))

        df = df[df['Year'] == year] if year else df
        df = df[df["video_type"] == video_type] if video_type else df

        month_or_year = "Month" if year else "Year"

        df = df.groupby([month_or_year, "video_category"], as_index=False, observed=True).size()
        df["Rank"] = df.groupby(month_or_year, observed=True)["size"].rank(method="first", ascending=False).astype(int)
        df = df.rename(columns={"video_category": "Video Category",  "size": "Count"})
        df = df[df["Rank"] <= limit]

        threshold = df[month_or_year].nunique() * THRESHOLD // 100
        periods_in_top = df.groupby("Video Category", observed=True)[month_or_year].nunique()
        top_interest = periods_in_top[periods_in_top >= threshold].index.tolist()

        df = df.sort_values([month_or_year, "Rank"]).reset_index(drop=True)
        return df, top_interest
