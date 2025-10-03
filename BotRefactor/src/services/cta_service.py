"""
CTA (Call to Arms) service for managing CTA threads.
"""

import asyncio
import re
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional

import discord


class CTAService:
    """
    Service for managing CTA (Call to Arms) threads.
    
    Handles creation, scheduling, and closing of CTA threads across multiple
    regear channels with automatic cleanup.
    
    Attributes:
        translation_func: Function to get translated strings
        role_channel_mapping: Mapping of channel names to role names
    """
    
    ROLE_CHANNEL_MAPPING = {
        "⚔️-regear-dps": "⚔️ DPS",
        "💚-regear-healer": "💚 Healer",
        "🟡-regear-support": "🟡 Support",
        "🔵-regear-tank": "🔵 Tank",
        "🐴-regear-bm": "🐴 BM",
        "💣-regear-bomb": "💣 Bomb",
        "regear-dps": "DPS",
        "regear-healer": "Healer",
        "regear-support": "Support",
        "regear-tank": "Tank",
        "regear-bm": "BM",
        "regear-bomb": "Bomb",
    }
    
    def __init__(
        self,
        translation_func: Callable[[str], str],
    ):
        """
        Initialize the CTA service.
        
        Args:
            translation_func: Function to get translated text
        """
        self.translation_func = translation_func
    
    async def create_cta_threads(
        self,
        guild: discord.Guild,
        date: str,
        time: str,
    ) -> List[discord.Thread]:
        """
        Create CTA threads in all regear channels.
        
        Args:
            guild: Discord guild where threads will be created
            date: CTA date in dd/mm/yyyy format
            time: CTA time in hh:mm format
            
        Returns:
            List of created thread objects
        """
        try:
            dt = datetime.strptime(f"{date} {time}", "%d/%m/%Y %H:%M")
        except ValueError:
            raise ValueError(self.translation_func("cta_invalid_format"))
        
        created_threads = []
        
        for channel_name, role_name in self.ROLE_CHANNEL_MAPPING.items():
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            role = discord.utils.get(guild.roles, name=role_name)
            
            if not channel or not role:
                continue
            
            try:
                thread_name = f"CTA {date} {time} UTC {role_name}"
                thread = await channel.create_thread(
                    name=thread_name,
                    type=discord.ChannelType.public_thread,
                    auto_archive_duration=1440,
                )
                created_threads.append(thread)
                
                # Send initial message
                await thread.send(
                    self.translation_func("cta_thread_initial_message").format(
                        role=role.mention
                    )
                )
                
                # Schedule auto-close
                delay = (dt + timedelta(hours=24) - datetime.now()).total_seconds()
                if delay > 0:
                    asyncio.create_task(self._close_thread_later(thread, delay))
                    
            except Exception as e:
                print(f"Erro ao criar thread em {channel_name}: {e}")
        
        return created_threads
    
    async def _close_thread_later(self, thread: discord.Thread, delay: float) -> None:
        """
        Close a thread after a specified delay.
        
        Args:
            thread: Thread to close
            delay: Delay in seconds before closing
        """
        await asyncio.sleep(delay)
        try:
            await thread.send(self.translation_func("cta_thread_closing_message"))
            await asyncio.sleep(2)
            await thread.edit(archived=True, locked=True)
        except Exception as e:
            print(f"Erro ao fechar thread {thread.name}: {e}")
    
    def get_open_cta_groups(
        self,
        guild: discord.Guild,
    ) -> Dict[str, List[discord.Thread]]:
        """
        Get all open CTA threads grouped by date/time.
        
        Args:
            guild: Discord guild to search
            
        Returns:
            Dictionary mapping CTA labels to lists of threads
            Format: {"CTA 02/10/2025 12:00": [thread1, thread2, ...]}
        """
        cta_groups = {}
        
        channel_names = list(self.ROLE_CHANNEL_MAPPING.keys())
        
        for channel_name in channel_names:
            channel = discord.utils.get(guild.text_channels, name=channel_name)
            if not channel:
                continue
            
            for thread in channel.threads:
                if thread.name.startswith("CTA") and not thread.archived:
                    # Parse thread name: "CTA dd/mm/yyyy hh:mm UTC Role"
                    match = re.search(r"CTA (\d{2}/\d{2}/\d{4}) (\d{2}:\d{2})", thread.name)
                    if match:
                        thread_date = match.group(1)
                        thread_time = match.group(2)
                        cta_label = f"CTA {thread_date} {thread_time}"
                        
                        if cta_label not in cta_groups:
                            cta_groups[cta_label] = []
                        cta_groups[cta_label].append(thread)
        
        return cta_groups
    
    async def close_cta_threads(
        self,
        threads: List[discord.Thread],
        guild: discord.Guild,
    ) -> int:
        """
        Close a list of CTA threads.
        
        Args:
            threads: List of threads to close
            guild: Discord guild
            
        Returns:
            Number of threads successfully closed
        """
        closed_count = 0
        
        for thread in threads:
            if thread and not thread.archived:
                try:
                    # Get role mention from channel
                    role_mention = self._get_role_mention_for_thread(thread, guild)
                    
                    # Send final message
                    if role_mention:
                        await thread.send(
                            f"🔒 Os Regears para esse CTA foram encerrados. "
                            f"Caso tenha esquecido de postar, ou qualquer outro motivo, "
                            f"abra um ticket ou mande mensagem para {role_mention}."
                        )
                    else:
                        await thread.send(self.translation_func("cta_close_final_message"))
                    
                    await asyncio.sleep(1)
                    await thread.edit(archived=True, locked=True)
                    closed_count += 1
                except Exception as e:
                    print(f"Erro ao fechar thread {thread.name}: {e}")
        
        return closed_count
    
    def _get_role_mention_for_thread(
        self,
        thread: discord.Thread,
        guild: discord.Guild,
    ) -> Optional[str]:
        """
        Get the role mention for a CTA thread based on its parent channel.
        
        Args:
            thread: Thread to get role for
            guild: Discord guild
            
        Returns:
            Role mention string or None
        """
        if not thread.parent:
            return None
        
        channel_name = thread.parent.name
        role_name = self.ROLE_CHANNEL_MAPPING.get(channel_name, "")
        
        if role_name:
            role = discord.utils.get(guild.roles, name=role_name)
            if role:
                return role.mention
        
        return None
