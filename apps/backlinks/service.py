from .models import AISearch, SearchResult, ResultSentence
import csv
import io
from django.http import HttpResponse


def create_search_result_csv(ai_search: AISearch):
    search_results =  SearchResult.objects.filter(ai_search=ai_search)
    headings = ["Backlink On", "Preview", "AI Score", "Price", "Anchor Text", "Directions"]
    file = io.StringIO()
    writer = csv.writer(file)
    writer.writerow(headings)
    for result in search_results:
        sentences = ResultSentence.objects.filter(search_result=result)
        sentence_texts = "...".join([i.complete_sentence for i in sentences])
        cost = result.site.cost if result.site else ""
        row = [result.url, sentence_texts, "", cost, result.anchor_text, result.directions]
        writer.writerow(row)
    file.seek(0)
    return file

def create_search_result_csv_response(ai_search: AISearch):
    response = HttpResponse(
            content_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{ai_search.primary_keyword}.csv"'},
    )
    search_results =  SearchResult.objects.filter(ai_search=ai_search)
    writer = csv.writer(response)
    headings = ["Backlink On", "Preview", "AI Score", "Price", "Anchor Text", "Directions"]
    writer.writerow(headings)
    for result in search_results:
        sentences = ResultSentence.objects.filter(search_result=result)
        sentence_texts = "...".join([i.complete_sentence for i in sentences])
        cost = result.site.cost if result.site else ""
        row = [result.url, sentence_texts, "", cost, result.anchor_text, result.directions]
        writer.writerow(row)
    return response