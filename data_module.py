import asyncio
from datetime import datetime, timedelta
from t_tech.invest import CandleInterval


async def load_historical_candles(client, figi, years=1, interval=CandleInterval.CANDLE_INTERVAL_1_MIN):
    """Загружает исторические минутные свечи за указанное количество лет."""
    dt_to = datetime.utcnow()
    dt_from = dt_to - timedelta(days=365 * years)

    candles = []

    print(f"[load_historical_candles] Начинаем загрузку для {figi}, период: {years} лет")
    print(f"[load_historical_candles] Тип клиента: {type(client)}")
    print(f"[load_historical_candles] Доступен get_all_candles: {hasattr(client, 'get_all_candles')}")
    print(f"[load_historical_candles] Доступен market_data: {hasattr(client, 'market_data')}")

    # СПОСОБ 1: Используем get_all_candles (основной)
    if hasattr(client, 'get_all_candles'):
        try:
            print(f"[load_historical_candles] Используем get_all_candles...")
            candle_count = 0
            async for candle in client.get_all_candles(
                    figi=figi,
                    from_=dt_from,
                    to=dt_to,
                    interval=interval
            ):
                candles.append({
                    "time": candle.time,
                    "close": candle.close.units + candle.close.nano / 1e9
                })
                candle_count += 1

                # Показываем прогресс
                if candle_count % 100 == 0:
                    print(f"[load_historical_candles] Загружено {candle_count} свечей...")

            print(f"[load_historical_candles] Успешно загружено {len(candles)} свечей через get_all_candles")
            return candles
        except Exception as e:
            print(f"[load_historical_candles] Ошибка в get_all_candles: {type(e).__name__}: {e}")

    # СПОСОБ 2: Используем market_data.get_candles (резервный)
    if hasattr(client, 'market_data') and hasattr(client.market_data, 'get_candles'):
        try:
            print(f"[load_historical_candles] Используем market_data.get_candles...")

            # В этой версии SDK get_candles принимает параметры напрямую
            response = await client.market_data.get_candles(
                figi=figi,
                from_=dt_from,
                to=dt_to,
                interval=interval
            )

            for candle in response.candles:
                candles.append({
                    "time": candle.time,
                    "close": candle.close.units + candle.close.nano / 1e9
                })

            print(f"[load_historical_candles] Загружено {len(candles)} свечей через market_data.get_candles")
            return candles
        except Exception as e:
            print(f"[load_historical_candles] Ошибка в market_data.get_candles: {type(e).__name__}: {e}")

    # Если ничего не сработало
    print(f"[load_historical_candles] КРИТИЧЕСКАЯ ОШИБКА: Не удалось загрузить данные для {figi}")
    print(f"[load_historical_candles] Доступные атрибуты клиента: {[a for a in dir(client) if not a.startswith('_')]}")
    return []


async def stream_candles(client, figi_list, callback):
    """Подписывается на потоковые свечи для указанных FIGI (современный стиль)."""
    # Создаем потоковый менеджер
    stream = client.create_market_data_stream()
    print(f"[stream_candles] Создан поток: {type(stream)}")

    # Импортируем необходимые классы
    from t_tech.invest import CandleInstrument, SubscriptionInterval

    # Формируем список инструментов для подписки
    instruments = [
        CandleInstrument(
            figi=figi,
            interval=SubscriptionInterval.SUBSCRIPTION_INTERVAL_ONE_MINUTE
        ) for figi in figi_list
    ]

    # Подписываемся на свечи с ожиданием закрытия (waiting_close)
    stream.candles.waiting_close().subscribe(instruments)
    print(f"✅ Подписались на потоковые данные для {len(figi_list)} инструментов")

    # Обрабатываем входящие сообщения из потока
    # Поток автоматически отправляет pong в ответ на ping
    try:
        async for marketdata in stream:
            if marketdata.candle:
                candle = marketdata.candle
                await callback(candle.figi, candle)
    except asyncio.CancelledError:
        print("Поток отменен")
        raise
    except Exception as e:
        print(f"❌ Ошибка в потоке: {e}")
        raise
    finally:
        # Безопасно закрываем поток, если он еще существует
        try:
            if stream is not None:
                await stream.stop()
        except Exception as e:
            # Игнорируем ошибки при остановке, особенно если stream уже None
            pass