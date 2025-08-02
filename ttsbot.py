import discord
from gtts import gTTS
import os
import asyncio
from collections import deque

TOKEN = "MTQwMDk3NDM2MTA0NDcxMzUxMg.G9ybuL.V0pkhCfMPmIpzQiL_E-71TcJTUmC6GxGCMD1GQ"
FFMPEG_PATH = "C:/ffmpeg/bin/ffmpeg.exe"

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.voice_states = True
client = discord.Client(intents=intents)

voice_clients = {}
audio_queues = {}
guild_text_channels = {}

@client.event
async def on_ready():
    print(f"Logged in as {client.user}")

@client.event
async def on_message(message):
    if message.author == client.user:
        return

    content = message.content.lower()
    print(f"Message received: {message.content}")

    if content == "!join":
        if message.author.voice:
            channel = message.author.voice.channel
            if message.guild.id in voice_clients:
                await message.channel.send("Already connected.")
                return
            vc = await channel.connect()
            voice_clients[message.guild.id] = vc
            audio_queues[message.guild.id] = deque()

            text_channel = discord.utils.get(message.guild.text_channels, name=channel.name)
            if text_channel:
                guild_text_channels[message.guild.id] = text_channel.name
            else:
                guild_text_channels[message.guild.id] = "vc-sidechat"

            await message.channel.send(f"Joined voice channel: {channel.name}")

            
            join_text = f"Joined the {channel.name} voice channel"
            audio_queues[message.guild.id].append((join_text, message.channel))
            await process_queue(message.guild.id)

        else:
            await message.channel.send("You must be in a voice channel.")
        return

    if content == "!leave":
        vc = voice_clients.get(message.guild.id)
        if vc:
            await vc.disconnect()
            voice_clients.pop(message.guild.id, None)
            audio_queues.pop(message.guild.id, None)
            guild_text_channels.pop(message.guild.id, None)
            await message.channel.send("Left the voice channel.")
        else:
            await message.channel.send("Not connected.")
        return

    valid_text_channel = guild_text_channels.get(message.guild.id, "vc-sidechat")

    if message.channel.name == valid_text_channel:
        vc = voice_clients.get(message.guild.id)
        if vc and vc.is_connected():
            tts_text = f"{message.author.display_name} said: {message.content}"
            print(f"Message received: {tts_text}")
            audio_queues[message.guild.id].append((tts_text, message.channel))
            await process_queue(message.guild.id)

async def process_queue(guild_id):
    vc = voice_clients.get(guild_id)
    queue = audio_queues.get(guild_id)

    if not vc or not queue:
        print("No voice client or queue found.")
        return

    if vc.is_playing():
        print("Currently playing. Waiting...")
        return

    if not queue:
        print("Queue is empty.")
        return

    tts_text, _ = queue.popleft()
    print(f"Processing TTS: {tts_text}")

    try:
        tts = gTTS(tts_text)
        tts.save("tts.mp3")
        print(f"tts.mp3 saved at: {os.path.abspath('tts.mp3')}")
    except Exception as e:
        print(f"TTS generation failed: {e}")
        return

    def after_playing(error):
        if error:
            print(f"Playback error: {error}")
        else:
            print("Playback finished.")

        try:
            os.remove("tts.mp3")
            print("Deleted tts.mp3")
        except Exception as e:
            print(f"Failed to delete tts.mp3: {e}")

        coro = process_queue(guild_id)
        fut = asyncio.run_coroutine_threadsafe(coro, client.loop)
        try:
            fut.result()
        except Exception as e:
            print(f"Queue continuation error: {e}")

    print("Playing audio now...")
    vc.play(discord.FFmpegPCMAudio(executable=FFMPEG_PATH, source="tts.mp3"), after=after_playing)

client.run(TOKEN)