from pax_db import PAXDatabase


class PriceCalculator:

    @staticmethod
    def calculate_prices(results):
        ec_price_1 = 0
        ec_price_2 = 0
        korpus_count = 0
        article_count = 0

        for index, row in results.iterrows():
            article_no = row['Article No']
            quantity = row['Quantity']
            article_count = article_count + quantity

            if str(row['Category']).startswith('Korpus'):
                korpus_count += quantity

            article_price_1, article_price_2 = PAXDatabase.get_price_by_article_no(article_no)

            article_price_1 = article_price_1 * quantity
            article_price_2 = article_price_2 * quantity

            ec_price_1 = ec_price_1 + article_price_1
            ec_price_2 = ec_price_2 + article_price_2

        return ec_price_1, ec_price_2, korpus_count, article_count
