import requests
import json
from luts import *
import numpy as np


def construct_base_url(rasdaman_server=rasdaman_server):
    base_url = (
        rasdaman_server + "?SERVICE=WCS&VERSION=2.0.1&REQUEST=ProcessCoverages&QUERY="
    )
    return base_url


def construct_wcps_query_url(base_url, query_string):
    full_url = base_url + query_string
    return full_url


def get_coverage_list(variable):
    return coverages.get(variable, [])


def construct_count_annual_days_above_or_below_threshold_wcps_query_string(
    coverage,
    operator,
    threshold,
    start_year,
    end_year,
    x_coord,
    y_coord,
    format="application/json",
):
    # convert inputs to strings
    threshold = str(threshold)
    x_coord = str(x_coord)
    y_coord = str(y_coord)

    query_string = f"""
    for $cov in ({coverage})
    let $threshold := {threshold},
        $start_year := "{start_year}",
        $end_year := "{end_year}",
        $x_coord := {x_coord},
        $y_coord := {y_coord}
    return encode(
      coverage result
      over $pt t($start_year : $end_year)
      values ( sum($cov[x($x_coord), y($y_coord), ansi($pt : $pt)] {operator} $threshold) )
    , "{format}")
    """
    return query_string


def construct_get_annual_mmm_stat_wcps_query_string(
    coverage,
    operator,
    start_year,
    end_year,
    x_coord,
    y_coord,
    format="application/json",
):
    # convert inputs to strings
    x_coord = str(x_coord)
    y_coord = str(y_coord)

    query_string = f"""
    for $cov in ({coverage})
    let $start_year := "{start_year}",
        $end_year := "{end_year}",
        $x_coord := {x_coord},
        $y_coord := {y_coord}
    return encode(
      coverage result
      over $pt t($start_year : $end_year)
      values {operator} ( $cov[x($x_coord), y($y_coord), ansi($pt : $pt)] )
    , "{format}")
    """
    return query_string


###  Dynamic Indicator Functions


# the function below can be used for summer days, deep winter days, wet days, days with more than X precipitation
def count_annual_days_above_or_below_threshold(
    variable,
    operator,
    threshold,
    start_year,
    end_year,
    x_coord,
    y_coord,
):
    base_url = construct_base_url()
    coverage_list = get_coverage_list(variable)
    results = {}
    for coverage in coverage_list:
        query_string = (
            construct_count_annual_days_above_or_below_threshold_wcps_query_string(
                coverage=coverage,
                operator=operator,
                threshold=threshold,
                start_year=start_year,
                end_year=end_year,
                x_coord=x_coord,
                y_coord=y_coord,
            )
        )
        full_url = construct_wcps_query_url(base_url, query_string)
        response = requests.get(full_url)
        if response.status_code == 200:
            results[coverage] = {"stats": {}, "data": {}}
            data = json.loads(response.text)
            # label each element in the data list return with the appropriate year
            years = list(range(start_year, end_year + 1))
            for year, val in zip(years, data):
                results[coverage]["data"][year] = val

            results[coverage]["stats"]["max"] = np.nanmax(data)
            results[coverage]["stats"]["mean"] = np.nanmean(data)
            results[coverage]["stats"]["min"] = np.nanmin(data)
        else:
            results[coverage] = f"Error: {response.status_code}"
    return results


# the function below can be used for extremes: max 1 day precip, min 1 day temp
#  values are returned for each year in the range specified, so we can get stats like mean of the maximums, etc.
def get_annual_mmm_stat(
    variable,
    operator,
    start_year,
    end_year,
    x_coord,
    y_coord,
):
    base_url = construct_base_url()
    coverage_list = get_coverage_list(variable)
    results = {}
    for coverage in coverage_list:
        query_string = construct_get_annual_mmm_stat_wcps_query_string(
            coverage=coverage,
            operator=operator,
            start_year=start_year,
            end_year=end_year,
            x_coord=x_coord,
            y_coord=y_coord,
        )
        full_url = construct_wcps_query_url(base_url, query_string)
        response = requests.get(full_url)
        if response.status_code == 200:
            results[coverage] = {"stats": {}, "data": {}}
            data = json.loads(response.text)
            # label each element in the data list return with the appropriate year
            years = list(range(start_year, end_year + 1))
            for year, val in zip(years, data):
                results[coverage]["data"][year] = val

            results[coverage]["stats"]["max"] = np.nanmax(data)
            results[coverage]["stats"]["mean"] = np.nanmean(data)
            results[coverage]["stats"]["min"] = np.nanmin(data)
        else:
            results[coverage] = f"Error: {response.status_code}"
    return results


# this function just omits the operator from the previous function to get raw annual values
# we can then sort these values as needed for indicators like hot/cold day threshold which depend on percentiles or nth highest value
def get_raw_annual_values(
    variable,
    start_year,
    end_year,
    x_coord,
    y_coord,
):
    base_url = construct_base_url()
    coverage_list = get_coverage_list(variable)
    results = {}
    for coverage in coverage_list:
        query_string = construct_get_annual_mmm_stat_wcps_query_string(
            coverage=coverage,
            operator="",  # omitting the operator will give us all values
            start_year=start_year,
            end_year=end_year,
            x_coord=x_coord,
            y_coord=y_coord,
        )
        full_url = construct_wcps_query_url(base_url, query_string)
        response = requests.get(full_url)
        if response.status_code == 200:
            results[coverage] = {"stats": {}, "data": {}}
            data = json.loads(response.text)
            # label each element in the data list return with the appropriate year
            years = list(range(start_year, end_year + 1))
            for year, val in zip(years, data):
                results[coverage]["data"][year] = val

            results[coverage]["stats"]["max"] = np.nanmax(data)
            results[coverage]["stats"]["mean"] = np.nanmean(data)
            results[coverage]["stats"]["min"] = np.nanmin(data)
        else:
            results[coverage] = f"Error: {response.status_code}"
    return results


# process to get nth highest value per year
def get_nth_highest_per_year(data, n):
    nth_highest = {}
    for year, values in data.items():
        sorted_values = sorted(values, reverse=True)
        if len(sorted_values) >= n:
            nth_highest[year] = sorted_values[n - 1]
        else:
            nth_highest[year] = None
    return nth_highest
