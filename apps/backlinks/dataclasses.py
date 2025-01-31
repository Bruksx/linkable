from dataclasses import dataclass
from typing import List, Optional

@dataclass
class Sentence:
    highlight_link: str
    complete_sentence: str

@dataclass
class Result:
    url: str
    sentences: List[Sentence]

@dataclass
class Data:
    topic: str
    result: List[Result]
    domain_list: List[str]
    landing_page: str
    domain_not_found: List[str]
    generated_phrases: List[str]