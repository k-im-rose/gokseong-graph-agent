# 확인 문항 점검 결과 (① 색인, ② 검색은 자동, ③ 생성은 사람이 판정)

정답은 위키 원문에서 직접 확인했습니다. ①은 그래프에 사실이 있는지, ②는 에이전트가 모은 근거에 들어왔는지입니다.

| # | 유형 | 질문 | 그래프 | ① 색인 | ② 검색 | 근거 수 | 에이전트 경로 | ③ 생성 판정(사람) |
|---|---|---|---|---|---|---|---|---|
| 1 | 바꾸기 전에도 가능 | 곡성이 2016년 청룡영화상에서 받은 상과 수상자는 누구인가요? | 전 | 6/6 | 6/6 | 160 | find_start → route → expand(r=2) → check → synthesize |  |
| 1 | 바꾸기 전에도 가능 | 곡성이 2016년 청룡영화상에서 받은 상과 수상자는 누구인가요? | 후 | 6/6 | 6/6 | 160 | find_start → route → expand(r=2) → check → synthesize |  |
| 2 | 스키마 변경 필요 | 2016년 청룡영화상 수상자는 누구인가요? | 전 | 8/8 | 8/8 | 160 | find_start → route → expand(r=2) → check → synthesize |  |
| 2 | 스키마 변경 필요 | 2016년 청룡영화상 수상자는 누구인가요? | 후 | 8/8 | 8/8 | 160 | find_start → route → expand(r=2) → check → synthesize |  |
| 3 | 스키마 변경 필요 | 곡성에서 일광 역을 맡은 배우는 다른 영화에서 어떤 역을 맡았나요? | 전 | 3/3 | 3/3 | 97 | find_start → route → expand(r=2) → check → synthesize |  |
| 3 | 스키마 변경 필요 | 곡성에서 일광 역을 맡은 배우는 다른 영화에서 어떤 역을 맡았나요? | 후 | 3/3 | 3/3 | 50 | find_start → route → expand(r=2) → check → synthesize |  |
| 4 | 스키마 변경 필요 | 곡성 관련 인물 중 2016년에 두 곳 이상의 시상식에서 상을 받은 사람은 누구인가요? | 전 | 해당 없음 | 집계 0/5명 맞음, 틀린 사람 [] | 160 | find_start → route → expand(r=2) → check → aggregate → synthesize |  |
| 4 | 스키마 변경 필요 | 곡성 관련 인물 중 2016년에 두 곳 이상의 시상식에서 상을 받은 사람은 누구인가요? | 후 | 해당 없음 | 집계 5/5명 맞음, 틀린 사람 [] | 160 | find_start → route → expand(r=2) → check → aggregate → synthesize |  |
| 5 | 근거 없음 확인 | 곡성의 상영 시간과 관객 수는 얼마인가요? | 전 | 해당 없음 | 근거 없음으로 처리 (맞음) | 0 | find_start → route → expand(r=1) → deepen → expand(r=2) → deepen → expand(r=3) → check → synthesize |  |
| 5 | 근거 없음 확인 | 곡성의 상영 시간과 관객 수는 얼마인가요? | 후 | 해당 없음 | 근거 없음으로 처리 (맞음) | 28 | find_start → route → expand(r=1) → deepen → expand(r=2) → deepen → expand(r=3) → check → synthesize |  |
| 6 | 바꾸기 전에도 가능 | 곡성의 감독은 누구인가요? | 전 | 1/1 | 1/1 | 8 | find_start → route → expand(r=2) → check → synthesize |  |
| 6 | 바꾸기 전에도 가능 | 곡성의 감독은 누구인가요? | 후 | 1/1 | 1/1 | 36 | find_start → route → expand(r=2) → check → synthesize |  |
| 7 | 바꾸기 전에도 가능 | 곡성에서 전종구 역을 맡은 배우는 누구인가요? | 전 | 1/1 | 1/1 | 97 | find_start → route → expand(r=2) → check → synthesize |  |
| 7 | 바꾸기 전에도 가능 | 곡성에서 전종구 역을 맡은 배우는 누구인가요? | 후 | 1/1 | 1/1 | 2 | find_start → route → expand(r=2) → check → synthesize |  |
| 8 | 스키마 변경 필요 | 곡성에서 외지인 역을 맡은 배우가 2016년에 받은 상은 무엇인가요? | 전 | 3/3 | 3/3 | 160 | find_start → route → expand(r=2) → check → synthesize |  |
| 8 | 스키마 변경 필요 | 곡성에서 외지인 역을 맡은 배우가 2016년에 받은 상은 무엇인가요? | 후 | 3/3 | 3/3 | 6 | find_start → route → expand(r=2) → check → synthesize |  |
